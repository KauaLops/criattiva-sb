import re

from starlette.middleware.gzip import GZipMiddleware
from starlette.types import Receive, Scope, Send

# Respostas que trazem o token CSRF ou dados de sessão não são comprimidas. Comprimir segredo junto
# com texto que outra pessoa consegue influenciar abre espaço para ataques como o BREACH.
UNCOMPRESSED_PATHS = re.compile(r"^/api(?:/v1)?/(?:admin/(?:login|me)|store/auth/(?:login|me|verify|google))$")


class SelectiveGZipMiddleware(GZipMiddleware):
    """GZip para páginas, scripts, estilos e respostas da API, exceto as que levam segredos."""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and UNCOMPRESSED_PATHS.match(scope.get("path", "")):
            await self.app(scope, receive, send)
            return
        await super().__call__(scope, receive, send)
