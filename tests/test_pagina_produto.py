"""Página do produto (/produto/<slug>) e avaliações de quem comprou o produto."""
import pytest
from psycopg.types.json import Jsonb

from app.core import config


def _product_slug(db, product_id):
    return db.execute("SELECT slug FROM products WHERE id=%s", (product_id,)).fetchone()["slug"]


def _paid_order(db, email, product_id, payment_status="pago", status="recebido"):
    customer_id = db.execute("SELECT customer_id FROM customer_accounts WHERE email=%s", (email,)).fetchone()["customer_id"]
    db.execute(
        "INSERT INTO orders(order_number,customer_id,customer_name,customer_email,total,items,status,payment_status) "
        "VALUES(%s,%s,'Maria Cliente',%s,35,%s,%s,%s)",
        (f"CR-TESTE-{product_id[:6]}-{payment_status}", customer_id, email,
         Jsonb([{"product_id": product_id, "title": "Caneca", "quantity": 1}]), status, payment_status),
    )


def _review(client, csrf, product_id, rating=5, comment="Chegou linda, amei a estampa!"):
    return client.post("/api/v1/public/reviews", json={"rating": rating, "comment": comment, "product_id": product_id},
                       headers={"x-csrf-token": csrf})


def test_endereco_do_produto_abre_a_loja(client, db, make_product):
    slug = _product_slug(db, make_product())
    response = client.get(f"/produto/{slug}")
    assert response.status_code == 200 and "text/html" in response.headers["content-type"]
    assert "/js/store/product.js" in response.text


def test_api_devolve_o_produto_com_categoria_e_personalizacao(client, db, make_product):
    category = db.execute("INSERT INTO categories(name,slug) VALUES('Canecas','canecas') RETURNING id").fetchone()["id"]
    product_id = make_product(custom_options=[{"name": "Nome na caneca", "type": "text"}])
    db.execute("UPDATE products SET category_id=%s,images=%s WHERE id=%s", (category, Jsonb(["/uploads/a.jpg", "/uploads/b.jpg"]), product_id))
    data = client.get(f"/api/v1/public/products/{_product_slug(db, product_id)}").json()
    assert data["product"]["id"] == product_id
    assert data["product"]["category_name"] == "Canecas"
    assert data["product"]["images"] == ["/uploads/a.jpg", "/uploads/b.jpg"]
    assert data["product"]["custom_options"][0]["name"] == "Nome na caneca"
    assert data["reviews"] == []
    assert data["reviewSummary"] == {"total": 0, "average": None, "distribution": {"5": 0, "4": 0, "3": 0, "2": 0, "1": 0}, "tags": [], "withPhotos": 0, "verified": 0}


def test_produto_inativo_ou_inexistente_nao_aparece(client, db, make_product):
    product_id = make_product()
    slug = _product_slug(db, product_id)
    db.execute("UPDATE products SET active=false WHERE id=%s", (product_id,))
    assert client.get(f"/api/v1/public/products/{slug}").status_code == 404
    assert client.get("/api/v1/public/products/nao-existe").status_code == 404


@pytest.fixture
def so_quem_comprou(monkeypatch):
    monkeypatch.setattr(config, "REVIEWS_REQUIRE_PURCHASE", True)


def test_sem_a_regra_de_compra_qualquer_cliente_avalia(client, db, make_customer, make_product):
    """Enquanto a loja não está no ar (padrão), quem tem conta pode avaliar sem ter comprado."""
    product_id = make_product()
    csrf = make_customer()
    assert client.get(f"/api/v1/public/products/{_product_slug(db, product_id)}").json()["reviewsRequirePurchase"] is False
    assert _review(client, csrf, product_id).status_code == 201
    assert _review(client, csrf, product_id, comment="De novo!").status_code == 409


def test_so_quem_comprou_o_produto_pode_avaliar(client, db, make_customer, make_product, so_quem_comprou):
    product_id = make_product()
    csrf = make_customer()
    response = _review(client, csrf, product_id)
    assert response.status_code == 403 and "comprou" in response.json()["error"]
    _paid_order(db, "cliente@exemplo.com", product_id, payment_status="pendente")
    assert _review(client, csrf, product_id).status_code == 403  # pedido ainda não pago
    _paid_order(db, "cliente@exemplo.com", product_id)
    assert _review(client, csrf, product_id).status_code == 201
    assert _review(client, csrf, product_id, comment="De novo!").status_code == 409


def test_pedido_reembolsado_nao_conta_como_compra(client, db, make_customer, make_product, so_quem_comprou):
    product_id = make_product()
    csrf = make_customer()
    _paid_order(db, "cliente@exemplo.com", product_id, payment_status="reembolsado")
    assert _review(client, csrf, product_id).status_code == 403


def test_nota_zero_nao_vale_para_produto(client, db, make_customer, make_product):
    product_id = make_product()
    csrf = make_customer()
    _paid_order(db, "cliente@exemplo.com", product_id)
    assert _review(client, csrf, product_id, rating=0).status_code == 400


def test_avaliacao_aprovada_aparece_na_pagina_do_produto(client, db, make_customer, make_product):
    product_id = make_product()
    other_product = make_product(title="Quadro decorativo")
    csrf = make_customer(name="Maria Cliente Souza")
    _paid_order(db, "cliente@exemplo.com", product_id)
    assert _review(client, csrf, product_id, rating=4).status_code == 201
    slug = _product_slug(db, product_id)
    assert client.get(f"/api/v1/public/products/{slug}").json()["reviews"] == []  # ainda em moderação
    db.execute("UPDATE reviews SET approved=true")
    data = client.get(f"/api/v1/public/products/{slug}").json()
    assert len(data["reviews"]) == 1
    review = data["reviews"][0]
    assert review["rating"] == 4 and review["verified_purchase"] is True
    assert review["customer_name"] == "Maria S."
    assert data["reviewSummary"]["total"] == 1 and data["reviewSummary"]["average"] == 4.0
    assert data["reviewSummary"]["distribution"]["4"] == 1
    # A avaliação é deste produto: o outro continua sem avaliações.
    assert client.get(f"/api/v1/public/products/{_product_slug(db, other_product)}").json()["reviews"] == []


def test_avaliacao_geral_da_loja_continua_funcionando(client, make_customer):
    csrf = make_customer()
    response = client.post("/api/v1/public/reviews", json={"rating": 5, "comment": "Atendimento ótimo!"}, headers={"x-csrf-token": csrf})
    assert response.status_code == 201
