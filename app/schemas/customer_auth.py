import re
from dataclasses import dataclass

from ..core.constants import EMAIL_RE
from ..core.errors import DomainError

CODE_RE = re.compile(r"\d{6}")
MAX_NAME_LENGTH = 160
MAX_GOOGLE_CREDENTIAL_LENGTH = 10000


def normalize_email(value) -> str:
    email = str(value or "").strip().lower()
    if len(email) > 254 or not EMAIL_RE.fullmatch(email):
        raise DomainError("Informe um e-mail válido.")
    return email


def _code(value) -> str:
    code = str(value or "").strip()
    if not CODE_RE.fullmatch(code):
        raise DomainError("Digite o código de seis números enviado por e-mail.")
    return code


@dataclass(frozen=True)
class RegisterRequest:
    name: str
    email: str
    password: str

    @classmethod
    def from_payload(cls, body: dict) -> "RegisterRequest":
        name = str(body.get("name") or "").strip()
        email = normalize_email(body.get("email"))
        if not name or len(name) > MAX_NAME_LENGTH:
            raise DomainError("Informe seu nome.")
        return cls(name=name, email=email, password=str(body.get("password") or ""))


@dataclass(frozen=True)
class CodeRequest:
    """E-mail mais o código de seis números (confirmação de cadastro)."""

    email: str
    code: str

    @classmethod
    def from_payload(cls, body: dict) -> "CodeRequest":
        email = normalize_email(body.get("email"))
        return cls(email=email, code=_code(body.get("code")))


@dataclass(frozen=True)
class LoginRequest:
    email: str
    password: str

    @classmethod
    def from_payload(cls, body: dict) -> "LoginRequest":
        email = normalize_email(body.get("email"))
        password = str(body.get("password") or "")
        if not password:
            raise DomainError("Informe sua senha.")
        return cls(email=email, password=password)


@dataclass(frozen=True)
class PasswordResetRequest:
    email: str
    code: str
    password: str

    @classmethod
    def from_payload(cls, body: dict) -> "PasswordResetRequest":
        email = normalize_email(body.get("email"))
        code = _code(body.get("code"))
        return cls(email=email, code=code, password=str(body.get("password") or ""))


def google_credential(body: dict) -> str:
    credential = str(body.get("credential") or "")
    if not credential or len(credential) > MAX_GOOGLE_CREDENTIAL_LENGTH:
        raise DomainError("Não foi possível validar sua conta Google.")
    return credential


def account_response(account: dict) -> dict:
    """Dados da conta devolvidos ao navegador depois de entrar."""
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
