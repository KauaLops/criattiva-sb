from fastapi import APIRouter, Body, Depends, Request, Response

from ...core.config import GOOGLE_CLIENT_ID
from ...core.customer_dependencies import customer_auth_required, customer_write_auth
from ...core.errors import DomainError
from ...db import pool
from ...schemas.customer_auth import CodeRequest, LoginRequest, PasswordResetRequest, RegisterRequest, google_credential, normalize_email
from ...services.customer_accounts import CustomerAccountService
from ...services.customer_auth import clear_customer_session, set_customer_session
from ...services.rate_limit import rate_check

router = APIRouter()
service = CustomerAccountService(pool)


def session_starter(request: Request, response: Response):
    """Cria a sessão na mesma transação do login e grava o cookie na resposta."""
    return lambda connection, account_id: set_customer_session(connection, request, response, account_id)


@router.get("/api/store/auth/config")
def customer_auth_config():
    return {"google_client_id": GOOGLE_CLIENT_ID, "google_enabled": bool(GOOGLE_CLIENT_ID)}


@router.post("/api/store/auth/register", status_code=201)
def register_customer(request: Request, body: dict = Body(...)):
    rate_check(request, "customer_register")
    return service.register(RegisterRequest.from_payload(body))


@router.post("/api/store/auth/verify")
def verify_customer_email(request: Request, response: Response, body: dict = Body(...)):
    rate_check(request, "customer_verify")
    return service.verify_email(CodeRequest.from_payload(body), session_starter(request, response))


@router.post("/api/store/auth/login")
def login_customer(request: Request, response: Response, body: dict = Body(...)):
    rate_check(request, "customer_login")
    return service.login(LoginRequest.from_payload(body), session_starter(request, response))


@router.post("/api/store/auth/google")
def login_customer_google(request: Request, response: Response, body: dict = Body(...)):
    rate_check(request, "customer_google")
    if not GOOGLE_CLIENT_ID:
        raise DomainError("O acesso com Google ainda não foi configurado.", 503)
    return service.login_with_google(google_credential(body), GOOGLE_CLIENT_ID, session_starter(request, response))


@router.post("/api/store/auth/password/recovery")
def customer_password_recovery(request: Request, body: dict = Body(...)):
    rate_check(request, "customer_recovery")
    return service.request_password_reset(normalize_email(body.get("email")))


@router.post("/api/store/auth/password/reset")
def customer_password_reset(request: Request, body: dict = Body(...)):
    rate_check(request, "customer_password_reset")
    return service.reset_password(PasswordResetRequest.from_payload(body))


@router.get("/api/store/auth/me")
def customer_me(auth: dict = Depends(customer_auth_required)):
    return {"account": auth["account"], "csrfToken": auth["session"]["csrf_token"]}


@router.get("/api/store/auth/orders")
def customer_orders(auth: dict = Depends(customer_auth_required)):
    return service.recent_orders(auth["account"]["customer_id"])


@router.post("/api/store/auth/logout")
def logout_customer(response: Response, auth: dict = Depends(customer_write_auth)):
    service.logout(auth["session"]["session_id"])
    clear_customer_session(response)
    return {"ok": True}
