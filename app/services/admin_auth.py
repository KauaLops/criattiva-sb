from fastapi import Response

from ..core.config import IS_PRODUCTION, SESSION_COOKIE, SESSION_SECONDS

def return_admin(auth: dict) -> dict:
    return auth["admin"]

def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_SECONDS,
        httponly=True,
        secure=IS_PRODUCTION,
        samesite="strict",
        path="/api",
    )
