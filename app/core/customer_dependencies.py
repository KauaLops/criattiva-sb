from fastapi import Depends, Request

from ..db import pool
from ..services.customer_auth import get_customer, require_customer_csrf


def customer_auth_required(request: Request) -> dict:
    return get_customer(request, pool)


def customer_write_auth(request: Request, auth: dict = Depends(customer_auth_required)) -> dict:
    require_customer_csrf(request, auth)
    return auth
