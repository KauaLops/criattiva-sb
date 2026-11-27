from fastapi import Depends, Request

from ..db import pool
from ..security import get_admin, require_csrf


def auth_required(request: Request) -> dict:
    return get_admin(request, pool)


def write_auth(request: Request, auth: dict = Depends(auth_required)) -> dict:
    require_csrf(request, auth)
    return auth
