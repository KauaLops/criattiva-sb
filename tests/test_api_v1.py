"""Versionamento da API (/api/v1), compatibilidade de /api e documentação das rotas."""
import re
from pathlib import Path

from app.api.docs import api_routes, render_markdown

ROOT = Path(__file__).resolve().parents[1]


def test_v1_responde_sem_aviso_de_descontinuacao(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert "Deprecation" not in response.headers


def test_rota_antiga_continua_e_aponta_para_v1(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.headers["Deprecation"] == "true"
    assert response.headers["Link"] == '</api/v1/health>; rel="successor-version"'


def test_v1_e_rota_antiga_devolvem_o_mesmo(client):
    assert client.get("/api/v1/public/policies").json() == client.get("/api/public/policies").json()


def test_sessao_do_cliente_vale_na_v1(client, make_customer):
    make_customer(email="vera@exemplo.com", login=False)
    response = client.post("/api/v1/store/auth/login", json={"email": "vera@exemplo.com", "password": "senha-do-cliente-1"})
    assert response.status_code == 200, response.text
    assert client.get("/api/v1/store/auth/me").json()["account"]["email"] == "vera@exemplo.com"


def test_painel_na_v1_com_csrf(client, make_admin):
    email, password = make_admin()
    csrf = client.post("/api/v1/admin/login", json={"email": email, "password": password}).json()["csrfToken"]
    assert client.get("/api/v1/admin/products", params={"page": 1}).json()["total"] == 0
    assert client.post("/api/v1/admin/categories", json={"name": "Kits", "slug": "kits"}).status_code == 403
    assert client.post("/api/v1/admin/categories", json={"name": "Kits", "slug": "kits"}, headers={"x-csrf-token": csrf}).status_code == 201


def test_openapi_lista_so_a_v1(client):
    schema = client.get("/api/v1/openapi.json").json()
    paths = set(schema["paths"])
    assert "/api/v1/public/home" in paths
    assert not [path for path in paths if not path.startswith("/api/v1/")]


def test_pagina_de_docs_tem_politica_propria(client):
    response = client.get("/api/v1/docs")
    assert response.status_code == 200
    assert "cdn.jsdelivr.net" in response.headers["Content-Security-Policy"]
    assert "cdn.jsdelivr.net" not in client.get("/admin").headers["Content-Security-Policy"]


def test_toda_rota_tem_grupo_e_descricao(client):
    from app.main import app

    routes = api_routes(app)
    assert len(routes) >= 45
    assert [route.path for route in routes if not route.tags or not route.summary] == []


def test_docs_api_md_esta_atualizado(client):
    from app.main import app

    current = (ROOT / "docs" / "API.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    assert current == render_markdown(app), "Rode: python scripts/export_api_docs.py"


def test_front_usa_somente_a_v1():
    unversioned = []
    for script in (ROOT / "public" / "js").rglob("*.js"):
        unversioned += [f"{script.name}: {match}" for match in re.findall(r"[`'\"]/api/(?!v1/)[^`'\"]*", script.read_text(encoding="utf-8"))]
    assert unversioned == []


def test_loja_permite_o_mapa_do_google_no_rodape(client):
    politica = client.get("/").headers["Content-Security-Policy"]
    assert "frame-src https://accounts.google.com/gsi/ https://www.google.com https://maps.google.com " in politica
