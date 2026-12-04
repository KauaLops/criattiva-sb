"""Banners e campanhas: o local de exibição só aceita lugares que a loja sabe mostrar."""

import psycopg
import pytest


@pytest.fixture
def admin_csrf(client, make_admin):
    email, password = make_admin()
    return client.post("/api/v1/admin/login", json={"email": email, "password": password}).json()["csrfToken"]


def _create(client, csrf, **fields):
    body = {"title": "Quadro de MDF", "active": True, **fields}
    return client.post("/api/v1/admin/banners", json=body, headers={"x-csrf-token": csrf})


def test_banner_no_topo_aparece_na_loja(client, admin_csrf):
    response = _create(client, admin_csrf, placement="home")
    assert response.status_code == 201, response.text
    banners = client.get("/api/v1/public/home").json()["banners"]
    assert [(item["title"], item["placement"]) for item in banners] == [("Quadro de MDF", "home")]


@pytest.mark.parametrize(
    ("typed", "saved"),
    [("inicio", "home"), ("Início", "home"), ("Produtos", "products"), ("novidades", "news")],
)
def test_nomes_em_portugues_viram_o_local_certo(client, admin_csrf, typed, saved):
    response = _create(client, admin_csrf, placement=typed)
    assert response.status_code == 201, response.text
    assert response.json()["placement"] == saved


def test_local_desconhecido_e_recusado_com_mensagem_clara(client, admin_csrf):
    response = _create(client, admin_csrf, placement="lateral")
    assert response.status_code == 400
    assert "topo da página inicial" in response.json()["error"]


def test_editar_corrige_o_local(client, admin_csrf):
    banner_id = _create(client, admin_csrf, placement="products").json()["id"]
    response = client.put(f"/api/v1/admin/banners/{banner_id}", json={"placement": "início"}, headers={"x-csrf-token": admin_csrf})
    assert response.status_code == 200, response.text
    assert response.json()["placement"] == "home"


def test_banco_recusa_local_invalido(db):
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute("INSERT INTO banners(title, placement) VALUES ('Teste', 'inicio')")
