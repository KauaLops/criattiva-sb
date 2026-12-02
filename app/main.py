from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg.errors import ForeignKeyViolation, IntegrityError, UniqueViolation

from .core.errors import DomainError
from .core.config import IS_PRODUCTION, LOG, PUBLIC_DIR, UPLOAD_DIR
from .db import pool
from .api.routes import admin, auth, customer_auth, health, resources, storefront, web


@asynccontextmanager
async def lifespan(_app: FastAPI):
    pool.open()
    yield
    pool.close()


app = FastAPI(title="Criattiva.sb API", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; script-src 'self' https://accounts.google.com/gsi/client; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' data: https://fonts.gstatic.com; img-src 'self' data: https:; connect-src 'self' https://accounts.google.com/gsi/; "
        "frame-src https://accounts.google.com/gsi/; "
        "object-src 'none'; frame-ancestors 'none'",
    )
    if IS_PRODUCTION:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException):
    detail = exc.detail if isinstance(exc.detail, str) else "Não foi possível concluir a solicitação."
    return JSONResponse(status_code=exc.status_code, content={"error": detail}, headers=exc.headers)


@app.exception_handler(DomainError)
async def domain_exception_handler(_request: Request, exc: DomainError):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.message})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"error": "Confira os campos enviados."})


@app.exception_handler(IntegrityError)
async def integrity_exception_handler(_request: Request, exc: IntegrityError):
    if isinstance(exc, UniqueViolation):
        return JSONResponse(status_code=409, content={"error": "Já existe um registro com este identificador."})
    if isinstance(exc, ForeignKeyViolation):
        return JSONResponse(status_code=400, content={"error": "O registro vinculado não existe."})
    return JSONResponse(status_code=400, content={"error": "Confira os campos e valores informados."})


@app.exception_handler(Exception)
async def unexpected_exception_handler(_request: Request, exc: Exception):
    LOG.exception("Erro não tratado na API", exc_info=exc)
    message = "Ocorreu um erro interno." if IS_PRODUCTION else str(exc)
    return JSONResponse(status_code=500, content={"error": message})


for route_module in (auth, customer_auth, admin, resources, storefront, web, health):
    app.include_router(route_module.router)


app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")
app.mount("/", StaticFiles(directory=PUBLIC_DIR), name="public")
