import hmac
import os
import re
import smtplib
import secrets
from email.message import EmailMessage
from urllib.parse import urlparse

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response

from ...core.customer_dependencies import customer_auth_required, customer_write_auth
from ...db import pool
from ...security import hash_password, token_hash, verify_password
from ...services.customer_auth import clear_customer_session, set_customer_session
from ...services.rate_limit import rate_check

router = APIRouter()
EMAIL_RE = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()


def _email(value) -> str:
    email = str(value or "").strip().lower()
    if len(email) > 254 or not EMAIL_RE.fullmatch(email):
        raise HTTPException(status_code=400, detail="Informe um e-mail válido.")
    return email


def _smtp_config() -> tuple[str, int, bool, str, str, str]:
    host = os.getenv("SMTP_HOST", "").strip()
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASS", "")
    if not host or not user or not password:
        raise HTTPException(status_code=503, detail="O envio de códigos por e-mail ainda não foi configurado.")
    try:
        port = int(os.getenv("SMTP_PORT", "587"))
    except ValueError as exc:
        raise HTTPException(status_code=503, detail="A configuração do e-mail está inválida.") from exc
    return host, port, os.getenv("SMTP_SECURE", "false").lower() == "true", user, password, os.getenv("SMTP_FROM", user)


def _send_verification_code(email: str, name: str, code: str) -> None:
    host, port, secure, user, password, sender = _smtp_config()
    message = EmailMessage()
    message["Subject"] = "Confirme seu e-mail — Criattiva.sb"
    message["From"] = sender
    message["To"] = email
    message.set_content(
        f"Olá, {name}!\n\nSeu código para confirmar o e-mail da Criattiva.sb é: {code}\n\n"
        "Ele expira em 15 minutos. Se você não criou esta conta, ignore esta mensagem."
    )
    _deliver_customer_email(message, host, port, secure, user, password)


def _send_password_reset_code(email: str, name: str, code: str) -> None:
    host, port, secure, user, password, sender = _smtp_config()
    message = EmailMessage()
    message["Subject"] = "Redefina sua senha — Criattiva.sb"
    message["From"] = sender
    message["To"] = email
    message.set_content(
        f"Olá, {name}!\n\nSeu código para redefinir a senha da conta Criattiva.sb é: {code}\n\n"
        "Ele expira em 15 minutos. Se você não pediu a redefinição, ignore esta mensagem."
    )
    _deliver_customer_email(message, host, port, secure, user, password)


def _deliver_customer_email(message: EmailMessage, host: str, port: int, secure: bool, user: str, password: str) -> None:
    try:
        if secure:
            with smtplib.SMTP_SSL(host, port, timeout=12) as server:
                server.login(user, password)
                server.send_message(message)
        else:
            with smtplib.SMTP(host, port, timeout=12) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(user, password)
                server.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        raise HTTPException(status_code=503, detail="Não foi possível enviar o código agora. Confira o SMTP e tente novamente.") from exc


def _google_avatar(value) -> str | None:
    avatar = str(value or "").strip()
    if not avatar or len(avatar) > 2048:
        return None
    parsed = urlparse(avatar)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not (host == "googleusercontent.com" or host.endswith(".googleusercontent.com")):
        return None
    return avatar


def _account_payload(account: dict) -> dict:
    return {
        "id": str(account["id"]),
        "customer_id": str(account["customer_id"]),
        "email": account["email"],
        "avatar_url": account.get("avatar_url"),
        "name": account["name"],
        "phone": account.get("phone"),
        "address": account.get("address"),
        "google_connected": bool(account.get("google_connected") or account.get("google_sub")),
    }


@router.get("/api/store/auth/config")
def customer_auth_config():
    return {"google_client_id": GOOGLE_CLIENT_ID, "google_enabled": bool(GOOGLE_CLIENT_ID)}


@router.post("/api/store/auth/register", status_code=201)
def register_customer(request: Request, body: dict = Body(...)):
    rate_check(request, "customer_register")
    name = str(body.get("name") or "").strip()
    email = _email(body.get("email"))
    password = str(body.get("password") or "")
    if not name or len(name) > 160:
        raise HTTPException(status_code=400, detail="Informe seu nome.")
    try:
        password_hash = hash_password(password)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _smtp_config()
    code = f"{secrets.randbelow(1_000_000):06d}"
    with pool.connection() as connection:
        with connection.transaction():
            customer = connection.execute(
                "SELECT id FROM customers WHERE lower(email)=lower(%s) AND deleted_at IS NULL FOR UPDATE", (email,)
            ).fetchone()
            if customer:
                customer_id = customer["id"]
                # O e-mail ainda não foi confirmado: não troque o nome de um cliente que já existe.
                connection.execute(
                    "UPDATE customers SET name=%s,updated_at=now() WHERE id=%s AND COALESCE(trim(name),'')=''",
                    (name, customer_id),
                )
            else:
                customer_id = connection.execute(
                    "INSERT INTO customers(name,email) VALUES(%s,%s) RETURNING id", (name, email)
                ).fetchone()["id"]
            existing = connection.execute(
                "SELECT id,password_hash,google_sub,email_verified_at FROM customer_accounts WHERE lower(email)=lower(%s) FOR UPDATE", (email,)
            ).fetchone()
            if existing and existing["email_verified_at"]:
                raise HTTPException(status_code=409, detail="Já existe uma conta confirmada com este e-mail. Entre nela.")
            if existing and existing["google_sub"]:
                raise HTTPException(status_code=409, detail="Esta conta foi criada com o Google. Entre usando o botão Google.")
            if existing:
                account_id = existing["id"]
                connection.execute(
                    "UPDATE customer_accounts SET password_hash=%s,updated_at=now() WHERE id=%s", (password_hash, account_id)
                )
            else:
                account_id = connection.execute(
                    "INSERT INTO customer_accounts(customer_id,email,password_hash) VALUES(%s,%s,%s) RETURNING id",
                    (customer_id, email, password_hash),
                ).fetchone()["id"]
            connection.execute(
                """INSERT INTO customer_email_verifications(account_id,code_hash,expires_at,attempts)
                   VALUES(%s,%s,now()+interval '15 minutes',0)
                   ON CONFLICT(account_id) DO UPDATE SET code_hash=EXCLUDED.code_hash,
                   expires_at=EXCLUDED.expires_at,attempts=0,created_at=now()""",
                (account_id, token_hash(code)),
            )
    _send_verification_code(email, name, code)
    return {"verification_required": True, "email": email, "message": "Enviamos um código de confirmação para seu e-mail."}


@router.post("/api/store/auth/verify")
def verify_customer_email(request: Request, response: Response, body: dict = Body(...)):
    rate_check(request, "customer_verify")
    email = _email(body.get("email"))
    code = str(body.get("code") or "").strip()
    if not re.fullmatch(r"\d{6}", code):
        raise HTTPException(status_code=400, detail="Digite o código de seis números enviado por e-mail.")
    invalid_code = False
    csrf = None
    verified_account = None
    with pool.connection() as connection:
        with connection.transaction():
            row = connection.execute(
                """SELECT a.id,a.customer_id,a.email,a.avatar_url,a.google_sub,v.code_hash,c.name,c.phone,c.address
                   FROM customer_accounts a JOIN customers c ON c.id=a.customer_id
                   JOIN customer_email_verifications v ON v.account_id=a.id
                   WHERE lower(a.email)=lower(%s) AND v.expires_at>now() AND v.attempts<10
                   FOR UPDATE OF a,v""",
                (email,),
            ).fetchone()
            if not row:
                invalid_code = True
            elif not hmac.compare_digest(token_hash(code), row["code_hash"]):
                connection.execute("UPDATE customer_email_verifications SET attempts=attempts+1 WHERE account_id=%s", (row["id"],))
                invalid_code = True
            else:
                connection.execute("UPDATE customer_accounts SET email_verified_at=now(),updated_at=now() WHERE id=%s", (row["id"],))
                connection.execute("DELETE FROM customer_email_verifications WHERE account_id=%s", (row["id"],))
                csrf = set_customer_session(connection, request, response, row["id"])
                verified_account = row
    if invalid_code or not verified_account:
        raise HTTPException(status_code=400, detail="O código expirou ou não é válido.")
    return {"account": _account_payload(verified_account), "csrfToken": csrf}


@router.post("/api/store/auth/login")
def login_customer(request: Request, response: Response, body: dict = Body(...)):
    rate_check(request, "customer_login")
    email = _email(body.get("email"))
    password = str(body.get("password") or "")
    if not password:
        raise HTTPException(status_code=400, detail="Informe sua senha.")
    with pool.connection() as connection:
        account = connection.execute(
            """SELECT a.id,a.customer_id,a.email,a.avatar_url,a.password_hash,a.google_sub,a.email_verified_at,c.name,c.phone,c.address
               FROM customer_accounts a JOIN customers c ON c.id=a.customer_id WHERE lower(a.email)=lower(%s)""",
            (email,),
        ).fetchone()
        if not account or not account["password_hash"] or not verify_password(password, account["password_hash"]):
            raise HTTPException(status_code=401, detail="E-mail ou senha inválidos.")
        if not account["email_verified_at"]:
            raise HTTPException(status_code=403, detail="Confirme seu e-mail antes de entrar.")
        csrf = set_customer_session(connection, request, response, account["id"])
    return {"account": _account_payload(account), "csrfToken": csrf}


@router.post("/api/store/auth/google")
def login_customer_google(request: Request, response: Response, body: dict = Body(...)):
    rate_check(request, "customer_google")
    if not GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=503, detail="O acesso com Google ainda não foi configurado.")
    credential = str(body.get("credential") or "")
    if not credential or len(credential) > 10000:
        raise HTTPException(status_code=400, detail="Não foi possível validar sua conta Google.")
    try:
        from google.auth.transport.requests import Request as GoogleRequest
        from google.oauth2 import id_token

        identity = id_token.verify_oauth2_token(credential, GoogleRequest(), GOOGLE_CLIENT_ID)
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Não foi possível validar sua conta Google.") from exc
    email = _email(identity.get("email"))
    if identity.get("email_verified") is not True or not identity.get("sub"):
        raise HTTPException(status_code=401, detail="O Google não confirmou este endereço de e-mail.")
    name = str(identity.get("name") or email.split("@", 1)[0]).strip()[:160]
    google_sub = str(identity["sub"])
    avatar_url = _google_avatar(identity.get("picture"))
    with pool.connection() as connection:
        with connection.transaction():
            account = connection.execute(
                "SELECT a.id,a.customer_id,a.email,a.avatar_url,c.name,c.phone,c.address FROM customer_accounts a JOIN customers c ON c.id=a.customer_id WHERE a.google_sub=%s FOR UPDATE",
                (google_sub,),
            ).fetchone()
            if account:
                connection.execute(
                    "UPDATE customer_accounts SET avatar_url=COALESCE(%s,avatar_url),updated_at=now() WHERE id=%s",
                    (avatar_url, account["id"]),
                )
                account = {**account, "avatar_url": avatar_url or account["avatar_url"]}
            if not account:
                customer = connection.execute(
                    "SELECT id FROM customers WHERE lower(email)=lower(%s) AND deleted_at IS NULL FOR UPDATE", (email,)
                ).fetchone()
                if customer:
                    customer_id = customer["id"]
                    connection.execute("UPDATE customers SET name=%s,updated_at=now() WHERE id=%s", (name, customer_id))
                else:
                    customer_id = connection.execute("INSERT INTO customers(name,email) VALUES(%s,%s) RETURNING id", (name, email)).fetchone()["id"]
                account = connection.execute(
                    """SELECT a.id,a.customer_id,a.email,a.google_sub,a.avatar_url,c.name,c.phone,c.address
                       FROM customer_accounts a JOIN customers c ON c.id=a.customer_id
                       WHERE lower(a.email)=lower(%s) FOR UPDATE OF a,c""", (email,)
                ).fetchone()
                if account and account["google_sub"] and account["google_sub"] != google_sub:
                    raise HTTPException(status_code=409, detail="Este e-mail já está vinculado a outra conta Google.")
                if account:
                    connection.execute(
                        "UPDATE customer_accounts SET google_sub=%s,avatar_url=COALESCE(%s,avatar_url),email_verified_at=now(),updated_at=now() WHERE id=%s",
                        (google_sub, avatar_url, account["id"]),
                    )
                    account = {**account, "name": name, "avatar_url": avatar_url or account["avatar_url"]}
                else:
                    account = connection.execute(
                        """INSERT INTO customer_accounts(customer_id,email,google_sub,avatar_url,email_verified_at)
                           VALUES(%s,%s,%s,%s,now()) RETURNING id,customer_id,email,avatar_url""",
                        (customer_id, email, google_sub, avatar_url),
                    ).fetchone()
                    account = {**account, "name": name, "phone": None, "address": None}
            csrf = set_customer_session(connection, request, response, account["id"])
            account = {**account, "google_connected": True}
    return {"account": _account_payload(account), "csrfToken": csrf}


@router.post("/api/store/auth/password/recovery")
def customer_password_recovery(request: Request, body: dict = Body(...)):
    rate_check(request, "customer_recovery")
    email = _email(body.get("email"))
    _smtp_config()
    code = f"{secrets.randbelow(1_000_000):06d}"
    account = None
    with pool.connection() as connection:
        with connection.transaction():
            account = connection.execute(
                """SELECT a.id,c.name FROM customer_accounts a JOIN customers c ON c.id=a.customer_id
                   WHERE lower(a.email)=lower(%s) AND a.password_hash IS NOT NULL AND a.email_verified_at IS NOT NULL
                   FOR UPDATE OF a""",
                (email,),
            ).fetchone()
            if account:
                connection.execute(
                    """INSERT INTO customer_password_resets(account_id,code_hash,expires_at,attempts)
                       VALUES(%s,%s,now()+interval '15 minutes',0)
                       ON CONFLICT(account_id) DO UPDATE SET code_hash=EXCLUDED.code_hash,
                       expires_at=EXCLUDED.expires_at,attempts=0,created_at=now()""",
                    (account["id"], token_hash(code)),
                )
    if account:
        _send_password_reset_code(email, account["name"], code)
    return {"message": "Se a conta estiver cadastrada, enviaremos um código de recuperação para o e-mail informado."}


@router.post("/api/store/auth/password/reset")
def customer_password_reset(request: Request, body: dict = Body(...)):
    rate_check(request, "customer_password_reset")
    email = _email(body.get("email"))
    code = str(body.get("code") or "").strip()
    if not re.fullmatch(r"\d{6}", code):
        raise HTTPException(status_code=400, detail="Digite o código de seis números enviado por e-mail.")
    try:
        password_hash = hash_password(str(body.get("password") or ""))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    invalid_code = False
    reset = False
    with pool.connection() as connection:
        with connection.transaction():
            row = connection.execute(
                """SELECT a.id,r.code_hash FROM customer_accounts a
                   JOIN customer_password_resets r ON r.account_id=a.id
                   WHERE lower(a.email)=lower(%s) AND a.email_verified_at IS NOT NULL
                     AND r.expires_at>now() AND r.attempts<10
                   FOR UPDATE OF a,r""",
                (email,),
            ).fetchone()
            if not row:
                invalid_code = True
            elif not hmac.compare_digest(token_hash(code), row["code_hash"]):
                connection.execute("UPDATE customer_password_resets SET attempts=attempts+1 WHERE account_id=%s", (row["id"],))
                invalid_code = True
            else:
                connection.execute(
                    "UPDATE customer_accounts SET password_hash=%s,updated_at=now() WHERE id=%s",
                    (password_hash, row["id"]),
                )
                connection.execute("DELETE FROM customer_password_resets WHERE account_id=%s", (row["id"],))
                connection.execute("DELETE FROM customer_sessions WHERE account_id=%s", (row["id"],))
                reset = True
    if invalid_code or not reset:
        raise HTTPException(status_code=400, detail="O código expirou ou não é válido.")
    return {"message": "Senha alterada. Entre com sua nova senha."}


@router.get("/api/store/auth/me")
def customer_me(auth: dict = Depends(customer_auth_required)):
    return {"account": auth["account"], "csrfToken": auth["session"]["csrf_token"]}


@router.get("/api/store/auth/orders")
def customer_orders(auth: dict = Depends(customer_auth_required)):
    with pool.connection() as connection:
        rows = connection.execute(
            """SELECT order_number,status,payment_status,total,created_at
               FROM orders WHERE customer_id=%s AND deleted_at IS NULL
               ORDER BY created_at DESC LIMIT 50""",
            (auth["account"]["customer_id"],),
        ).fetchall()
    return {"orders": rows}


@router.post("/api/store/auth/logout")
def logout_customer(response: Response, auth: dict = Depends(customer_write_auth)):
    with pool.connection() as connection:
        connection.execute("DELETE FROM customer_sessions WHERE id=%s", (auth["session"]["session_id"],))
    clear_customer_session(response)
    return {"ok": True}
