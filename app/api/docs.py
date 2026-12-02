"""Gera a referência das rotas (docs/API.md) a partir das próprias rotas registradas no FastAPI.

Assim a documentação não fica desatualizada: um teste compara o arquivo com o que o código gera.
"""
from fastapi import FastAPI
from fastapi.routing import APIRoute

from ..core.config import API_V1_PREFIX
from ..core.customer_dependencies import customer_auth_required, customer_write_auth
from ..core.dependencies import auth_required, write_auth

# Da exigência mais forte para a mais fraca: a primeira encontrada define o acesso.
ACCESS_LEVELS = (
    (write_auth, "Painel + CSRF"),
    (auth_required, "Painel"),
    (customer_write_auth, "Cliente + CSRF"),
    (customer_auth_required, "Cliente"),
)
METHOD_ORDER = {"GET": 0, "POST": 1, "PUT": 2, "PATCH": 3, "DELETE": 4}


def _dependency_calls(dependant) -> set:
    calls = set()
    for dependency in dependant.dependencies:
        calls.add(dependency.call)
        calls |= _dependency_calls(dependency)
    return calls


def route_access(route: APIRoute) -> str:
    calls = _dependency_calls(route.dependant)
    return next((label for dependency, label in ACCESS_LEVELS if dependency in calls), "Pública")


def api_routes(app: FastAPI) -> list[APIRoute]:
    return [route for route in app.routes if isinstance(route, APIRoute) and route.include_in_schema and route.path.startswith(f"{API_V1_PREFIX}/")]


def render_markdown(app: FastAPI) -> str:
    lines = [
        "# Referência da API",
        "",
        "Arquivo gerado por `python scripts/export_api_docs.py` a partir das rotas do código. Não edite à mão.",
        "",
        f"Todas as rotas abaixo ficam em `{API_V1_PREFIX}`. O prefixo antigo `/api` (sem versão) continua aceito por compatibilidade",
        "e responde com o cabeçalho `Deprecation: true`. Erros voltam como `{\"error\": \"mensagem\"}`.",
        "",
        "Acesso: **Painel** exige a sessão do painel; **Cliente** exige a conta do cliente conectada; **+ CSRF** exige também o",
        "cabeçalho `x-csrf-token` recebido no login. No painel, cada seção ainda depende da permissão do perfil (principal, conteúdo ou vendas).",
        "",
        f"Com a documentação ligada (`API_DOCS`), a versão interativa fica em `{API_V1_PREFIX}/docs`.",
    ]
    by_tag: dict[str, list[APIRoute]] = {}
    for route in api_routes(app):
        by_tag.setdefault((route.tags or ["Outras"])[0], []).append(route)
    for tag in sorted(by_tag):
        lines += ["", f"## {tag}", "", "| Método | Rota | Acesso | Descrição |", "| --- | --- | --- | --- |"]
        rows = []
        for route in by_tag[tag]:
            for method in sorted(route.methods, key=lambda name: METHOD_ORDER.get(name, 9)):
                rows.append((route.path, METHOD_ORDER.get(method, 9), method, route_access(route), route.summary or route.name))
        for path, _order, method, access, summary in sorted(rows):
            lines.append(f"| {method} | `{path}` | {access} | {summary} |")
    return "\n".join(lines) + "\n"
