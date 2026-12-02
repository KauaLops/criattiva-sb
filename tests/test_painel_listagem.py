"""Listagem paginada, busca e filtros do painel, e regras do CRUD movidas para o serviço."""
import pytest

from app.repositories.admin_resources import escape_like
from app.schemas.admin_resources import MAX_PER_PAGE, ListQuery
from app.core.errors import DomainError


# ---------- Parâmetros (sem banco) ----------

def test_parametros_padrao():
    query = ListQuery.from_params("orders", {})
    assert (query.page, query.per_page, query.search, query.filters, query.offset) == (1, 20, "", {}, 0)


def test_per_page_tem_limite_e_offset_acompanha_a_pagina():
    query = ListQuery.from_params("orders", {"page": "3", "per_page": "999"})
    assert query.per_page == MAX_PER_PAGE
    assert query.offset == 2 * MAX_PER_PAGE


@pytest.mark.parametrize("params", [{"page": "0"}, {"page": "abc"}, {"per_page": "-5"}, {"q": "x" * 101}])
def test_parametros_invalidos_sao_recusados(params):
    with pytest.raises(DomainError):
        ListQuery.from_params("orders", params)


def test_filtros_sao_validados_e_convertidos():
    query = ListQuery.from_params("products", {"active": "false", "category_id": "7d3c6f1e-1f0a-4c55-9d4e-1a2b3c4d5e6f", "featured": ""})
    assert query.filters["active"] is False
    assert str(query.filters["category_id"]) == "7d3c6f1e-1f0a-4c55-9d4e-1a2b3c4d5e6f"
    assert "featured" not in query.filters
    with pytest.raises(DomainError):
        ListQuery.from_params("orders", {"status": "inventado"})
    with pytest.raises(DomainError):
        ListQuery.from_params("products", {"category_id": "nao-e-uuid"})


def test_filtro_que_a_secao_nao_tem_e_ignorado():
    assert ListQuery.from_params("customers", {"status": "pago"}).filters == {}


def test_curingas_da_busca_viram_texto():
    assert escape_like("50%_off\\") == "50\\%\\_off\\\\"


# ---------- API ----------

def _products(db, count, prefix="Produto"):
    for number in range(count):
        db.execute(
            "INSERT INTO products(title,slug,active,created_at) VALUES(%s,%s,%s,now() - make_interval(mins => %s))",
            (f"{prefix} {number:02d}", f"{prefix.lower()}-{number:02d}", number % 2 == 0, number),
        )


def test_sem_page_mantem_a_lista_simples(client, make_admin, login, db):
    _products(db, 3)
    login(*make_admin())
    response = client.get("/api/admin/products")
    assert response.status_code == 200
    assert isinstance(response.json(), list) and len(response.json()) == 3


def test_paginacao_devolve_pagina_e_totais(client, make_admin, login, db):
    _products(db, 25)
    login(*make_admin())
    first = client.get("/api/admin/products", params={"page": 1, "per_page": 10}).json()
    assert (first["total"], first["pages"], first["page"], first["per_page"]) == (25, 3, 1, 10)
    assert [row["title"] for row in first["items"][:2]] == ["Produto 00", "Produto 01"]
    last = client.get("/api/admin/products", params={"page": 3, "per_page": 10}).json()
    assert len(last["items"]) == 5
    seen = {row["id"] for page in (1, 2, 3) for row in client.get("/api/admin/products", params={"page": page, "per_page": 10}).json()["items"]}
    assert len(seen) == 25


def test_busca_e_filtro_juntos(client, make_admin, login, db):
    _products(db, 6)
    _products(db, 2, prefix="Caneca")
    login(*make_admin())
    found = client.get("/api/admin/products", params={"page": 1, "q": "caneca"}).json()
    assert found["total"] == 2
    active_only = client.get("/api/admin/products", params={"page": 1, "q": "produto", "active": "true"}).json()
    assert active_only["total"] == 3 and all(row["active"] for row in active_only["items"])


def test_busca_com_porcentagem_nao_vira_curinga(client, make_admin, login, db):
    _products(db, 3)
    login(*make_admin())
    assert client.get("/api/admin/products", params={"page": 1, "q": "%"}).json()["total"] == 0


def test_lixeira_fica_fora_da_listagem(client, make_admin, login, db):
    _products(db, 2)
    db.execute("UPDATE products SET deleted_at=now() WHERE slug='produto-00'")
    login(*make_admin())
    assert client.get("/api/admin/products", params={"page": 1}).json()["total"] == 1


def test_filtro_invalido_responde_400(client, make_admin, login):
    login(*make_admin())
    response = client.get("/api/admin/orders", params={"page": 1, "status": "qualquer"})
    assert response.status_code == 400
    assert "filtro status" in response.json()["error"]


def test_listagem_paginada_respeita_permissao(client, make_admin, login):
    login(*make_admin(email="vendas@criattiva.test", role="vendas"))
    assert client.get("/api/admin/news", params={"page": 1}).status_code == 403
    assert client.get("/api/admin/inexistente", params={"page": 1}).status_code == 404


def test_pedidos_filtrados_por_status(client, make_admin, login, db):
    for number, status in enumerate(["recebido", "recebido", "cancelado"]):
        db.execute("INSERT INTO orders(order_number,customer_name,status) VALUES(%s,'Ana',%s)", (f"CR-{number}", status))
    login(*make_admin())
    data = client.get("/api/admin/orders", params={"page": 1, "status": "recebido"}).json()
    assert data["total"] == 2 and {row["status"] for row in data["items"]} == {"recebido"}
    assert client.get("/api/admin/orders", params={"page": 1, "q": "CR-2"}).json()["total"] == 1


# ---------- Regras do CRUD (agora no serviço) ----------

def test_editar_politica_guarda_versao_anterior(client, make_admin, login, db):
    csrf = login(*make_admin())
    policy = db.execute("SELECT id,title FROM policies ORDER BY policy_key LIMIT 1").fetchone()
    before = db.execute("SELECT count(*)::int AS n FROM policy_versions WHERE policy_id=%s", (policy["id"],)).fetchone()["n"]
    response = client.put(f"/api/admin/policies/{policy['id']}", json={"title": policy["title"]}, headers={"x-csrf-token": csrf})
    assert response.status_code == 200, response.text
    after = db.execute("SELECT count(*)::int AS n FROM policy_versions WHERE policy_id=%s", (policy["id"],)).fetchone()["n"]
    assert after == before + 1
    db.execute("DELETE FROM policy_versions WHERE policy_id=%s", (policy["id"],))


def test_editar_produto_inexistente_responde_404(client, make_admin, login):
    csrf = login(*make_admin())
    response = client.put("/api/admin/products/7d3c6f1e-1f0a-4c55-9d4e-1a2b3c4d5e6f", json={"title": "X"}, headers={"x-csrf-token": csrf})
    assert response.status_code == 404
    assert response.json()["error"] == "Produto não encontrado."


def test_excluir_restaurar_e_auditar(client, make_admin, login, db):
    csrf = login(*make_admin())
    created = client.post("/api/admin/categories", json={"name": "Canecas", "slug": "canecas"}, headers={"x-csrf-token": csrf})
    assert created.status_code == 201, created.text
    category_id = created.json()["id"]
    assert client.delete(f"/api/admin/categories/{category_id}", headers={"x-csrf-token": csrf}).status_code == 200
    assert [row["id"] for row in client.get("/api/admin/categories/trash").json()] == [category_id]
    assert client.patch(f"/api/admin/categories/{category_id}/restore", json={}, headers={"x-csrf-token": csrf}).status_code == 200
    actions = [row["action"] for row in db.execute("SELECT action FROM audit_logs WHERE entity='categories' ORDER BY id").fetchall()]
    assert actions == ["create", "soft_delete", "restore"]


def test_pedido_nao_pode_ser_criado_nem_excluido_pelo_painel(client, make_admin, login, db):
    csrf = login(*make_admin())
    assert client.post("/api/admin/orders", json={"status": "recebido"}, headers={"x-csrf-token": csrf}).status_code == 405
    order_id = db.execute("INSERT INTO orders(order_number) VALUES('CR-X') RETURNING id").fetchone()["id"]
    assert client.delete(f"/api/admin/orders/{order_id}", headers={"x-csrf-token": csrf}).status_code == 405


def test_historico_registra_mudanca_de_status(client, make_admin, login, db):
    csrf = login(*make_admin())
    order_id = db.execute("INSERT INTO orders(order_number,payment_method) VALUES('CR-H','Dinheiro') RETURNING id").fetchone()["id"]
    response = client.put(f"/api/admin/orders/{order_id}", json={"status": "em_producao", "notes": "Começou"}, headers={"x-csrf-token": csrf})
    assert response.status_code == 200, response.text
    history = client.get(f"/api/admin/orders/{order_id}/history").json()
    assert [(row["old_status"], row["new_status"], row["note"]) for row in history] == [("recebido", "em_producao", "Começou")]
