import hmac
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request, Response

from ..core.config import IS_PRODUCTION
from ..repositories.customer_accounts import CustomerAccountRepository
from ..security import make_token, token_hash

CUSTOMER_SESSION_COOKIE = "criattiva_customer_session"
CUSTOMER_SESSION_SECONDS = 30 * 24 * 60 * 60


def set_customer_session(connection, request: Request, response: Response, account_id) -> str:
    token = make_token()
    csrf = secrets.token_urlsafe(24)
    CustomerAccountRepository(connection).insert_session(
        account_id,
        token_hash(token),
        csrf,
        datetime.now(timezone.utc) + timedelta(seconds=CUSTOMER_SESSION_SECONDS),
        request.client.host if request.client else None,
        request.headers.get("user-agent", "")[:500],
    )
    response.set_cookie(
        CUSTOMER_SESSION_COOKIE,
        token,
        max_age=CUSTOMER_SESSION_SECONDS,
        httponly=True,
        secure=IS_PRODUCTION,
        samesite="lax",
        path="/api",
    )
    return csrf


def clear_customer_session(response: Response) -> None:
    response.delete_cookie(CUSTOMER_SESSION_COOKIE, path="/api", secure=IS_PRODUCTION, samesite="lax")


def get_customer(request: Request, pool) -> dict:
    raw_token = request.cookies.get(CUSTOMER_SESSION_COOKIE, "")
    if len(raw_token) < 40:
        raise HTTPException(status_code=401, detail="Entre na sua conta para continuar.")
    with pool.connection() as connection:
        row = CustomerAccountRepository(connection).find_session(token_hash(raw_token))
    if not row:
        raise HTTPException(status_code=401, detail="Sua sessão expirou. Entre novamente.")
    if not row["email_verified_at"]:
        raise HTTPException(status_code=403, detail="Confirme seu e-mail antes de comprar.")
    return {
        "account": {
            **{key: row[key] for key in ("account_id", "customer_id", "email", "avatar_url", "name", "phone", "address")},
            "google_connected": bool(row["google_sub"]),
        },
        "session": row,
    }


def require_customer_csrf(request: Request, auth: dict) -> None:
    supplied = request.headers.get("x-csrf-token", "")
    if not supplied or not hmac.compare_digest(supplied, auth["session"]["csrf_token"]):
        raise HTTPException(status_code=403, detail="Validação de segurança inválida. Atualize a página e tente novamente.")
