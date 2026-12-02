"""Logs estruturados com identificador de requisição e compressão gzip das respostas."""
import json
import logging
import sys

import pytest

from app.core.compression import UNCOMPRESSED_PATHS
from app.core.logging import JsonFormatter, RequestIdFilter, new_request_id, request_id_var


@pytest.fixture
def http_logs():
    """Guarda os registros do logger de requisições durante o teste."""
    records = []

    class ListHandler(logging.Handler):
        def emit(self, record):
            records.append(record)

    handler = ListHandler()
    handler.addFilter(RequestIdFilter())
    logger = logging.getLogger("criattiva.http")
    logger.addHandler(handler)
    yield records
    logger.removeHandler(handler)


# ---------- Identificador da requisição ----------

def test_toda_resposta_tem_x_request_id(client):
    response = client.get("/api/v1/health")
    assert len(response.headers["X-Request-ID"]) == 32


def test_id_seguro_do_proxy_e_reaproveitado_e_o_estranho_e_trocado(client):
    assert client.get("/api/v1/health", headers={"X-Request-ID": "proxy-abc-12345"}).headers["X-Request-ID"] == "proxy-abc-12345"
    replaced = client.get("/api/v1/health", headers={"X-Request-ID": "<script>alert(1)</script>"}).headers["X-Request-ID"]
    assert replaced != "<script>alert(1)</script>" and len(replaced) == 32


def test_new_request_id_recusa_curto_ou_longo():
    assert new_request_id("abc") != "abc"
    assert new_request_id("a" * 65) != "a" * 65


def test_log_da_requisicao_tem_campos_e_mesmo_id(client, http_logs):
    response = client.get("/api/v1/public/policies")
    record = next(item for item in http_logs if item.path == "/api/v1/public/policies")
    assert (record.method, record.status, record.request_id) == ("GET", 200, response.headers["X-Request-ID"])
    assert record.duration_ms >= 0 and record.levelno == logging.INFO


def test_arquivos_estaticos_nao_entram_no_log(client, http_logs):
    client.get("/js/admin/resources.js")
    assert [item.path for item in http_logs] == []


def test_formato_json_inclui_campos_extras_e_erro():
    token = request_id_var.set("req-teste-123")
    try:
        record = logging.LogRecord("criattiva.teste", logging.ERROR, __file__, 1, "Falhou %s", ("agora",), None)
        try:
            raise ValueError("detalhe")
        except ValueError:
            record.exc_info = sys.exc_info()
        record.status = 500
        RequestIdFilter().filter(record)
        entry = json.loads(JsonFormatter().format(record))
    finally:
        request_id_var.reset(token)
    assert entry["message"] == "Falhou agora"
    assert (entry["level"], entry["request_id"], entry["status"]) == ("ERROR", "req-teste-123", 500)
    assert "ValueError: detalhe" in entry["exception"]


def test_erro_interno_devolve_id_para_rastrear(client, http_logs):
    from fastapi.routing import APIRoute
    from fastapi.testclient import TestClient

    from app.main import app

    def explode():
        raise RuntimeError("falha simulada")

    route = APIRoute("/api/v1/teste-erro-interno", explode, methods=["GET"])
    app.router.routes.insert(0, route)
    try:
        response = TestClient(app, raise_server_exceptions=False).get("/api/v1/teste-erro-interno")
    finally:
        app.router.routes.remove(route)
    assert response.status_code == 500
    assert response.json()["requestId"] == response.headers["X-Request-ID"]
    record = next(item for item in http_logs if item.path == "/api/v1/teste-erro-interno")
    assert record.status == 500 and record.levelno == logging.ERROR


# ---------- Compressão ----------

def test_arquivos_grandes_vem_comprimidos(client):
    response = client.get("/js/admin/resources.js", headers={"Accept-Encoding": "gzip"})
    assert response.headers.get("content-encoding") == "gzip"
    assert "function" in response.text


def test_respostas_pequenas_nao_sao_comprimidas(client):
    assert "content-encoding" not in client.get("/api/v1/health", headers={"Accept-Encoding": "gzip"}).headers


@pytest.mark.parametrize("path", ["/api/v1/admin/login", "/api/admin/me", "/api/v1/store/auth/me", "/api/store/auth/verify", "/api/v1/store/auth/google"])
def test_respostas_com_token_nao_sao_comprimidas(path):
    assert UNCOMPRESSED_PATHS.match(path)


@pytest.mark.parametrize("path", ["/api/v1/admin/products", "/api/v1/public/home", "/api/v1/admin/me/extra"])
def test_demais_respostas_podem_ser_comprimidas(path):
    assert not UNCOMPRESSED_PATHS.match(path)
