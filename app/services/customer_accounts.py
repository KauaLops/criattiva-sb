import hmac
import secrets
from collections.abc import Callable
from urllib.parse import urlparse

from ..core.errors import DomainError
from ..repositories.customer_accounts import CustomerAccountRepository
from ..schemas.customer_auth import MAX_NAME_LENGTH, CodeRequest, LoginRequest, PasswordResetRequest, RegisterRequest, account_response, normalize_email
from ..security import hash_password, token_hash, verify_password
from . import customer_email

# Recebe a conexão e o id da conta, grava a sessão e devolve o token CSRF.
SessionStarter = Callable[[object, object], str]
INVALID_CODE = "O código expirou ou não é válido."


def new_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _hash_new_password(password: str) -> str:
    try:
        return hash_password(password)
    except ValueError as exc:
        raise DomainError(str(exc)) from exc


def google_avatar(value) -> str | None:
    """Aceita só fotos HTTPS hospedadas pelo Google; qualquer outra URL é descartada."""
    avatar = str(value or "").strip()
    if not avatar or len(avatar) > 2048:
        return None
    parsed = urlparse(avatar)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not (host == "googleusercontent.com" or host.endswith(".googleusercontent.com")):
        return None
    return avatar


def verify_google_identity(credential: str, client_id: str) -> dict:
    """Confere a assinatura do token do Google Identity Services e devolve os dados da pessoa."""
    try:
        from google.auth.transport.requests import Request as GoogleRequest
        from google.oauth2 import id_token

        return id_token.verify_oauth2_token(credential, GoogleRequest(), client_id)
    except Exception as exc:
        raise DomainError("Não foi possível validar sua conta Google.", 401) from exc


class CustomerAccountService:
    """Regras das contas de cliente: cadastro com código por e-mail, login, Google e redefinição de senha."""

    def __init__(self, pool):
        self.pool = pool

    def register(self, request: RegisterRequest) -> dict:
        password_hash = _hash_new_password(request.password)
        customer_email.smtp_settings()  # falha antes de gravar se o e-mail não estiver configurado
        code = new_code()
        with self.pool.connection() as connection, connection.transaction():
            accounts = CustomerAccountRepository(connection)
            customer = accounts.lock_customer_by_email(request.email)
            if customer:
                customer_id = customer["id"]
                # O e-mail ainda não foi confirmado: não troque o nome de um cliente que já existe.
                accounts.fill_blank_customer_name(customer_id, request.name)
            else:
                customer_id = accounts.insert_customer(request.name, request.email)
            existing = accounts.lock_account_by_email(request.email)
            if existing and existing["email_verified_at"]:
                raise DomainError("Já existe uma conta confirmada com este e-mail. Entre nela.", 409)
            if existing and existing["google_sub"]:
                raise DomainError("Esta conta foi criada com o Google. Entre usando o botão Google.", 409)
            if existing:
                account_id = existing["id"]
                accounts.set_password(account_id, password_hash)
            else:
                account_id = accounts.insert_account(customer_id, request.email, password_hash)
            accounts.save_verification_code(account_id, token_hash(code))
        customer_email.send_verification_code(request.email, request.name, code)
        return {"verification_required": True, "email": request.email, "message": "Enviamos um código de confirmação para seu e-mail."}

    def verify_email(self, request: CodeRequest, start_session: SessionStarter) -> dict:
        result = None
        with self.pool.connection() as connection, connection.transaction():
            accounts = CustomerAccountRepository(connection)
            row = accounts.lock_pending_verification(request.email)
            if row and hmac.compare_digest(token_hash(request.code), row["code_hash"]):
                accounts.confirm_email(row["id"])
                result = {"account": account_response(row), "csrfToken": start_session(connection, row["id"])}
            elif row:
                accounts.add_verification_attempt(row["id"])
        # O erro sai depois do commit para a tentativa errada continuar contada.
        if not result:
            raise DomainError(INVALID_CODE)
        return result

    def login(self, request: LoginRequest, start_session: SessionStarter) -> dict:
        with self.pool.connection() as connection:
            account = CustomerAccountRepository(connection).find_for_login(request.email)
            if not account or not account["password_hash"] or not verify_password(request.password, account["password_hash"]):
                raise DomainError("E-mail ou senha inválidos.", 401)
            if not account["email_verified_at"]:
                raise DomainError("Confirme seu e-mail antes de entrar.", 403)
            csrf = start_session(connection, account["id"])
        return {"account": account_response(account), "csrfToken": csrf}

    def login_with_google(self, credential: str, client_id: str, start_session: SessionStarter) -> dict:
        identity = verify_google_identity(credential, client_id)
        email = normalize_email(identity.get("email"))
        if identity.get("email_verified") is not True or not identity.get("sub"):
            raise DomainError("O Google não confirmou este endereço de e-mail.", 401)
        name = str(identity.get("name") or email.split("@", 1)[0]).strip()[:MAX_NAME_LENGTH]
        google_sub = str(identity["sub"])
        avatar_url = google_avatar(identity.get("picture"))
        with self.pool.connection() as connection, connection.transaction():
            accounts = CustomerAccountRepository(connection)
            account = accounts.lock_by_google_sub(google_sub)
            if account:
                accounts.update_avatar(account["id"], avatar_url)
                account = {**account, "avatar_url": avatar_url or account["avatar_url"]}
            else:
                account = self._link_or_create_google_account(accounts, email, name, google_sub, avatar_url)
            csrf = start_session(connection, account["id"])
        return {"account": account_response({**account, "google_connected": True}), "csrfToken": csrf}

    def _link_or_create_google_account(self, accounts: CustomerAccountRepository, email: str, name: str, google_sub: str, avatar_url: str | None) -> dict:
        customer = accounts.lock_customer_by_email(email)
        if customer:
            customer_id = customer["id"]
            accounts.set_customer_name(customer_id, name)
        else:
            customer_id = accounts.insert_customer(name, email)
        account = accounts.lock_with_customer_by_email(email)
        if account and account["google_sub"] and account["google_sub"] != google_sub:
            raise DomainError("Este e-mail já está vinculado a outra conta Google.", 409)
        if account:
            accounts.link_google(account["id"], google_sub, avatar_url)
            return {**account, "name": name, "avatar_url": avatar_url or account["avatar_url"]}
        created = accounts.insert_google_account(customer_id, email, google_sub, avatar_url)
        return {**created, "name": name, "phone": None, "address": None}

    def request_password_reset(self, email: str) -> dict:
        customer_email.smtp_settings()
        code = new_code()
        with self.pool.connection() as connection, connection.transaction():
            accounts = CustomerAccountRepository(connection)
            account = accounts.lock_for_password_recovery(email)
            if account:
                accounts.save_reset_code(account["id"], token_hash(code))
        if account:
            customer_email.send_password_reset_code(email, account["name"], code)
        # Mesma resposta com ou sem conta, para não revelar quais e-mails estão cadastrados.
        return {"message": "Se a conta estiver cadastrada, enviaremos um código de recuperação para o e-mail informado."}

    def reset_password(self, request: PasswordResetRequest) -> dict:
        password_hash = _hash_new_password(request.password)
        done = False
        with self.pool.connection() as connection, connection.transaction():
            accounts = CustomerAccountRepository(connection)
            row = accounts.lock_pending_reset(request.email)
            if row and hmac.compare_digest(token_hash(request.code), row["code_hash"]):
                accounts.finish_password_reset(row["id"], password_hash)
                done = True
            elif row:
                accounts.add_reset_attempt(row["id"])
        if not done:
            raise DomainError(INVALID_CODE)
        return {"message": "Senha alterada. Entre com sua nova senha."}

    def recent_orders(self, customer_id) -> dict:
        with self.pool.connection() as connection:
            return {"orders": CustomerAccountRepository(connection).recent_orders(customer_id)}

    def logout(self, session_id) -> None:
        with self.pool.connection() as connection:
            CustomerAccountRepository(connection).delete_session(session_id)
