import bcrypt
import hashlib
import hmac
import os
import secrets

from fastapi import HTTPException, Request

ROLE_CAPABILITIES = {
    "principal": {"*"},
    "conteudo": {"dashboard", "news", "banners", "pages", "policies", "about"},
    "vendas": {"dashboard", "products", "categories", "orders", "customers", "reviews", "quote_requests"},
}


def token_hash(value: str) -> str:
    secret = os.getenv("SESSION_SECRET") or "criattiva-sb-development-only"
    return hmac.new(secret.encode(), value.encode(), hashlib.sha256).hexdigest()


def make_token() -> str:
    return secrets.token_urlsafe(32)


def hash_password(password: str) -> str:
    if len(password) < 12 or len(password.encode("utf-8")) > 72:
        raise ValueError("A senha deve ter de 12 a 72 bytes.")
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=12)).decode("ascii")


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("ascii"))
    except (ValueError, TypeError):
        return False


def has_capability(admin: dict, capability: str) -> bool:
    allowed = ROLE_CAPABILITIES.get(admin.get("role"), set())
    return "*" in allowed or capability in allowed


def require_capability(admin: dict, capability: str) -> None:
    if not has_capability(admin, capability):
        raise HTTPException(status_code=403, detail="Você não tem permissão para esta área.")


def get_admin(request: Request, pool) -> dict:
    raw_token = request.cookies.get("criattiva_admin_session", "")
    if len(raw_token) < 40:
        raise HTTPException(status_code=401, detail="Sessão administrativa necessária.")
    with pool.connection() as connection:
        row = connection.execute(
            """SELECT s.id AS session_id, s.csrf_token, a.id, a.name, a.email, a.role
               FROM admin_sessions s JOIN admins a ON a.id=s.admin_id
               WHERE s.token_hash=%s AND s.expires_at>now() AND a.active=true""",
            (token_hash(raw_token),),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="Sua sessão expirou. Entre novamente.")
    return {"admin": {key: row[key] for key in ("id", "name", "email", "role")}, "session": row}


def require_csrf(request: Request, auth: dict) -> None:
    supplied = request.headers.get("x-csrf-token", "")
    expected = auth["session"]["csrf_token"]
    if not supplied or not hmac.compare_digest(supplied, expected):
        raise HTTPException(status_code=403, detail="Validação de segurança inválida. Atualize a página e tente novamente.")
