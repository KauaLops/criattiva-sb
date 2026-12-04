import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from psycopg.errors import ForeignKeyViolation, IntegrityError, UniqueViolation

from .core.compression import SelectiveGZipMiddleware
from .core.errors import DomainError
from .core.logging import configure_logging, current_request_id, new_request_id, request_id_var
from .core.config import API_DOCS, API_V1_PREFIX, IS_PRODUCTION, LEGACY_API_PREFIX, LOG, PUBLIC_DIR, UPLOAD_DIR
from .db import pool
from .api.routes import admin, auth, customer_auth, health, payments, resources, storefront, web

configure_logging(IS_PRODUCTION)
HTTP_LOG = LOG.getChild("http")
# Arquivos estáticos não entram no log de requisições, para não esconder o que importa.
STATIC_PREFIXES = ("/css/", "/js/", "/assets/", "/uploads/", "/favicon")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    pool.open()
    yield
    pool.close()


API_DESCRIPTION = """API da loja Criattiva.sb e do painel administrativo.

- Rotas do painel (`/admin/...`) exigem a sessão do painel; as de escrita também exigem o cabeçalho `x-csrf-token`.
- Rotas da conta do cliente (`/store/auth/...`) e a finalização de pedido usam a sessão do cliente e o mesmo cabeçalho CSRF.
- Erros sempre voltam como `{"error": "mensagem"}`.
- O prefixo sem versão (`/api/...`) continua aceito por compatibilidade e responde com o cabeçalho `Deprecation: true`.
"""
DOCS_PATH = f"{API_V1_PREFIX}/docs"
DOCS_CSP = (
    "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "img-src 'self' data: https://fastapi.tiangolo.com; connect-src 'self'; object-src 'none'; frame-ancestors 'none'"
)
app = FastAPI(
    title="Criattiva.sb API",
    version="1.0.0",
    description=API_DESCRIPTION,
    docs_url=DOCS_PATH if API_DOCS else None,
    redoc_url=None,
    openapi_url=f"{API_V1_PREFIX}/openapi.json" if API_DOCS else None,
    lifespan=lifespan,
)
# Fica por dentro dos outros middlewares: assim vê a resposta inteira e respeita o tamanho mínimo.
app.add_middleware(SelectiveGZipMiddleware, minimum_size=1000)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path.startswith(f"{LEGACY_API_PREFIX}/") and not path.startswith(f"{API_V1_PREFIX}/"):
        # Rota antiga sem versão: continua funcionando, mas aponta para a versão atual.
        response.headers["Deprecation"] = "true"
        response.headers["Link"] = f'<{API_V1_PREFIX}{path[len(LEGACY_API_PREFIX):]}>; rel="successor-version"'
    if path == DOCS_PATH:
        # A página do Swagger UI carrega scripts do CDN e um script embutido; só ela recebe esta política.
        response.headers["Content-Security-Policy"] = DOCS_CSP
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault(
        "Content-Security-Policy",
        # Mercado Pago: o formulário do cartão (Card Payment Brick) carrega o SDK e abre os campos do cartão em quadros próprios.
        "default-src 'self'; script-src 'self' https://accounts.google.com/gsi/client https://sdk.mercadopago.com https://*.mercadopago.com https://*.mlstatic.com; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' data: https://fonts.gstatic.com https://*.mlstatic.com; img-src 'self' data: https:; "
        "connect-src 'self' https://accounts.google.com/gsi/ https://*.mercadopago.com https://*.mercadolibre.com https://*.mlstatic.com; "
        "frame-src https://accounts.google.com/gsi/ https://www.google.com https://maps.google.com https://*.mercadopago.com https://*.mercadolibre.com https://*.mercadolivre.com; "
        "object-src 'none'; frame-ancestors 'none'",
    )
    if IS_PRODUCTION:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


@app.middleware("http")
async def request_context(request: Request, call_next):
    """Dá um identificador a cada requisição, devolve em X-Request-ID e registra uma linha de log ao final."""
    request_id = new_request_id(request.headers.get("x-request-id"))
    request_id_var.set(request_id)
    started = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        if not request.url.path.startswith(STATIC_PREFIXES):
            HTTP_LOG.log(
                logging.ERROR if status >= 500 else logging.INFO,
                "%s %s %s",
                request.method,
                request.url.path,
                status,
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status": status,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                    "client_ip": request.client.host if request.client else None,
                },
            )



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
    request_id = current_request_id()
    # O código permite achar o erro nos logs quando o cliente ou a equipe relatar o problema.
    return JSONResponse(status_code=500, content={"error": message, "requestId": request_id}, headers={"X-Request-ID": request_id})


API_ROUTERS = (auth, customer_auth, admin, resources, storefront, payments, health)
for route_module in API_ROUTERS:
    app.include_router(route_module.router, prefix=API_V1_PREFIX)
for route_module in API_ROUTERS:
    app.include_router(route_module.router, prefix=LEGACY_API_PREFIX, include_in_schema=False)
app.include_router(web.router, include_in_schema=False)


app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")
app.mount("/", StaticFiles(directory=PUBLIC_DIR), name="public")
