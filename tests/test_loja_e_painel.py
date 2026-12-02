"""Testes de ponta a ponta com o banco: contas de cliente, checkout, Pix, painel e permissões."""
import pytest
from psycopg.types.json import Jsonb

from tests.conftest import order_payload


def post_order(client, csrf, payload):
    return client.post("/api/public/orders", json=payload, headers={"x-csrf-token": csrf})


# ---------- Contas de cliente ----------

@pytest.fixture
def smtp(monkeypatch):
    """Simula o envio de e-mail e guarda os códigos enviados."""
    from app.services import customer_email

    for key, value in {"SMTP_HOST": "smtp.teste", "SMTP_USER": "loja@teste", "SMTP_PASS": "x"}.items():
        monkeypatch.setenv(key, value)
    sent = {}
    monkeypatch.setattr(customer_email, "send_verification_code", lambda email, name, code: sent.__setitem__(email, code))
    monkeypatch.setattr(customer_email, "send_password_reset_code", lambda email, name, code: sent.__setitem__(email, code))
    return sent


def test_cadastro_confirmacao_e_compra(client, smtp, make_product):
    product = make_product(stock=2)
    response = client.post("/api/store/auth/register", json={"name": "Joana", "email": "Joana@Exemplo.com", "password": "senha-segura-123"})
    assert response.status_code == 201, response.text
    assert client.post("/api/store/auth/verify", json={"email": "joana@exemplo.com", "code": "000000" if smtp["joana@exemplo.com"] != "000000" else "111111"}).status_code == 400
    verified = client.post("/api/store/auth/verify", json={"email": "joana@exemplo.com", "code": smtp["joana@exemplo.com"]})
    assert verified.status_code == 200, verified.text
    csrf = verified.json()["csrfToken"]
    assert post_order(client, csrf, order_payload(product)).status_code == 201
    orders = client.get("/api/store/auth/orders").json()["orders"]
    assert len(orders) == 1


def test_cadastro_nao_troca_nome_de_cliente_existente(client, smtp, db):
    """O cadastro ainda não confirmado não pode alterar o nome de um cliente que já existe."""
    db.execute("INSERT INTO customers(name,email) VALUES('Ana Verdadeira','ana@exemplo.com')")
    response = client.post("/api/store/auth/register", json={"name": "Invasor", "email": "ana@exemplo.com", "password": "senha-segura-123"})
    assert response.status_code == 201
    assert db.execute("SELECT name FROM customers WHERE email='ana@exemplo.com'").fetchone()["name"] == "Ana Verdadeira"


def test_conta_confirmada_nao_pode_ser_cadastrada_de_novo(client, smtp, make_customer):
    make_customer(email="bia@exemplo.com", login=False)
    response = client.post("/api/store/auth/register", json={"name": "Bia", "email": "bia@exemplo.com", "password": "senha-segura-123"})
    assert response.status_code == 409


def test_login_de_cliente(client, make_customer):
    make_customer(email="caio@exemplo.com", login=False)
    assert client.post("/api/store/auth/login", json={"email": "caio@exemplo.com", "password": "errada-123456"}).status_code == 401
    response = client.post("/api/store/auth/login", json={"email": "CAIO@exemplo.com", "password": "senha-do-cliente-1"})
    assert response.status_code == 200
    assert client.get("/api/store/auth/me").json()["account"]["email"] == "caio@exemplo.com"


def test_recuperacao_de_senha_do_cliente(client, smtp, make_customer):
    make_customer(email="duda@exemplo.com", login=False)
    assert client.post("/api/store/auth/password/recovery", json={"email": "duda@exemplo.com"}).status_code == 200
    response = client.post("/api/store/auth/password/reset", json={"email": "duda@exemplo.com", "code": smtp["duda@exemplo.com"], "password": "nova-senha-segura"})
    assert response.status_code == 200
    assert client.post("/api/store/auth/login", json={"email": "duda@exemplo.com", "password": "nova-senha-segura"}).status_code == 200


# ---------- Checkout ----------

def test_compra_exige_login(client, make_product):
    product = make_product()
    assert client.post("/api/public/orders", json=order_payload(product)).status_code == 401


def test_compra_exige_email_confirmado(client, make_customer, make_product):
    csrf = make_customer(verified=False)
    assert post_order(client, csrf, order_payload(make_product())).status_code == 403


def test_compra_exige_csrf(client, make_customer, make_product):
    make_customer()
    assert client.post("/api/public/orders", json=order_payload(make_product())).status_code == 403


def test_pedido_desconta_estoque_e_usa_preco_do_servidor(client, make_customer, make_product, stock_of):
    csrf = make_customer()
    product = make_product(price="35.00", stock=5)
    payload = order_payload(product, quantity=2)
    payload["items"][0]["price"] = "0.01"  # o preço enviado pelo navegador deve ser ignorado
    response = post_order(client, csrf, payload)
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["subtotal"] == 70.0
    assert data["shipping_total"] == 2.0
    assert float(data["total"]) == 72.0
    assert stock_of(product) == 3


def test_pedido_sem_estoque_e_recusado(client, make_customer, make_product, stock_of):
    csrf = make_customer()
    product = make_product(stock=1)
    response = post_order(client, csrf, order_payload(product, quantity=2))
    assert response.status_code == 400
    assert "Estoque insuficiente" in response.json()["error"]
    assert stock_of(product) == 1


def test_produto_sob_encomenda_nao_usa_estoque(client, make_customer, make_product, stock_of):
    csrf = make_customer()
    product = make_product(stock=0, made_to_order=True)
    assert post_order(client, csrf, order_payload(product, quantity=3)).status_code == 201
    assert stock_of(product) == 0


def test_personalizacao_obrigatoria(client, make_customer, make_product):
    csrf = make_customer()
    product = make_product(custom_options=[{"name": "Nome na caneca", "type": "text"}])
    assert post_order(client, csrf, order_payload(product)).status_code == 400
    payload = order_payload(product)
    payload["items"][0]["customizations"] = {"Nome na caneca": "Ana"}
    assert post_order(client, csrf, payload).status_code == 201


def test_pedido_fica_na_conta_de_quem_comprou(client, make_customer, make_product, db):
    product = make_product(stock=10)
    csrf = make_customer(email="primeira@exemplo.com")
    assert post_order(client, csrf, order_payload(product)).status_code == 201
    client.cookies.clear()
    make_customer(email="segunda@exemplo.com")
    assert client.get("/api/store/auth/orders").json()["orders"] == []


def test_pix_gera_codigo_com_valor_e_chave_da_loja(client, make_customer, make_product, db):
    db.execute(
        "UPDATE store_settings SET value=%s WHERE setting_key='payments'",
        (Jsonb({"methods": ["Pix", "Dinheiro"], "pixKey": "loja@exemplo.com", "pixReceiverName": "Loja Criattiva", "pixCity": "Serra Branca"}),),
    )
    csrf = make_customer()
    response = post_order(client, csrf, order_payload(make_product(price="35.00"), payment="Pix"))
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["payment_status"] == "pendente"
    assert data["pix"]["pix_key"] == "loja@exemplo.com"
    assert "540537.00" in data["pix"]["payload"]  # 35,00 + 2,00 de frete
    assert data["pix"]["qr_code"].startswith("data:image/svg+xml;base64,")


@pytest.mark.parametrize("config", [
    {"methods": ["Pix", "Dinheiro"]},
    {"methods": ["Pix", "Dinheiro"], "pixKey": "loja@exemplo.com"},
    {"methods": ["Pix", "Dinheiro"], "pixKey": "chave com espaço", "pixReceiverName": "Loja", "pixCity": "Serra Branca"},
])
def test_pix_fica_oculto_sem_configuracao_completa(client, make_customer, make_product, db, config):
    """Sem chave, titular e cidade válidos no painel, a loja não oferece Pix (não há mais dados fixos no código)."""
    db.execute("UPDATE store_settings SET value=%s WHERE setting_key='payments'", (Jsonb(config),))
    settings = client.get("/api/public/home").json()["settings"]
    assert settings["pixEnabled"] is False
    assert settings["payments"]["methods"] == ["Dinheiro"]
    csrf = make_customer()
    response = post_order(client, csrf, order_payload(make_product(), payment="Pix"))
    assert response.status_code == 400


def test_a_combinar_sem_pix_configurado(client, db):
    db.execute("UPDATE store_settings SET value=%s WHERE setting_key='payments'", (Jsonb({"methods": ["A combinar"]}),))
    assert client.get("/api/public/home").json()["settings"]["payments"]["methods"] == ["Cartão", "Dinheiro"]


# ---------- Avaliações ----------

def test_avaliacao_exige_conta_e_fica_em_moderacao(client, make_customer, db):
    assert client.post("/api/public/reviews", json={"customer_name": "X", "rating": 5, "comment": "Amei!"}).status_code == 401
    csrf = make_customer()
    response = client.post("/api/public/reviews", json={"customer_name": "Maria", "rating": 5, "comment": "Amei!"}, headers={"x-csrf-token": csrf})
    assert response.status_code == 201, response.text
    assert db.execute("SELECT approved FROM reviews").fetchone()["approved"] is False


# ---------- Painel administrativo ----------

def test_login_errado(client, make_admin):
    email, _password = make_admin()
    assert client.post("/api/admin/login", json={"email": email, "password": "senha-errada-123"}).status_code == 401


def test_painel_exige_login(client):
    assert client.get("/api/admin/products").status_code == 401


def test_escrita_exige_csrf(client, make_admin, login):
    csrf = login(*make_admin())
    body = {"title": "Bolsa", "slug": "bolsa", "price": "50"}
    assert client.post("/api/admin/products", json=body).status_code == 403
    response = client.post("/api/admin/products", json=body, headers={"x-csrf-token": csrf})
    assert response.status_code == 201, response.text


def test_perfil_de_vendas_nao_acessa_conteudo(client, make_admin, login):
    login(*make_admin(email="vendas@criattiva.test", role="vendas"))
    assert client.get("/api/admin/products").status_code == 200
    assert client.get("/api/admin/news").status_code == 403
    assert client.get("/api/admin/admins").status_code == 403


def test_pagamento_confirmado_pela_equipe_nao_volta_para_pendente(client, make_admin, login, make_customer, make_product, db):
    csrf_customer = make_customer()
    post_order(client, csrf_customer, order_payload(make_product(), payment="Dinheiro"))
    order_id = db.execute("SELECT id FROM orders").fetchone()["id"]
    csrf = login(*make_admin())
    response = client.put(f"/api/admin/orders/{order_id}", json={"payment_status": "pago"}, headers={"x-csrf-token": csrf})
    assert response.status_code == 200, response.text
    response = client.put(f"/api/admin/orders/{order_id}", json={"payment_status": "pendente"}, headers={"x-csrf-token": csrf})
    assert response.status_code == 400


def test_cancelar_pedido_pelo_painel_devolve_estoque(client, make_admin, login, make_customer, make_product, stock_of, db):
    product = make_product(stock=5)
    post_order(client, make_customer(), order_payload(product, quantity=2))
    assert stock_of(product) == 3
    order_id = db.execute("SELECT id FROM orders").fetchone()["id"]
    csrf = login(*make_admin())
    response = client.put(f"/api/admin/orders/{order_id}", json={"status": "cancelado"}, headers={"x-csrf-token": csrf})
    assert response.status_code == 200, response.text
    assert stock_of(product) == 5


def test_upload_recusa_arquivo_que_nao_e_imagem(client, make_admin, login):
    csrf = login(*make_admin())
    fake = ("foto.png", b"<html><script>alert(1)</script></html>", "image/png")
    assert client.post("/api/admin/media", files={"image": fake}, headers={"x-csrf-token": csrf}).status_code == 400
    real = ("foto.png", b"\x89PNG\r\n\x1a\n" + b"\x00" * 32, "image/png")
    response = client.post("/api/admin/media", files={"image": real}, headers={"x-csrf-token": csrf})
    assert response.status_code == 201
    from app.core.config import UPLOAD_DIR

    (UPLOAD_DIR / response.json()["url"].rsplit("/", 1)[1]).unlink()


# ---------- Monitoramento ----------

def test_health_e_ready(client):
    assert client.get("/api/health").json()["status"] == "ok"
    assert client.get("/api/ready").status_code == 200


# ---------- Páginas e arquivos estáticos ----------

@pytest.mark.parametrize("path,marker", [
    ("/", '/js/store/main.js'),
    ("/admin", '/js/admin/main.js'),
    ("/novidades", '/js/news.js'),
    ("/pagina/sobre", '/js/page.js'),
])
def test_paginas_html(client, path, marker):
    response = client.get(path)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert marker in response.text


def test_todos_os_css_e_js_das_paginas_existem(client):
    import re

    for path in ("/", "/admin", "/novidades", "/pagina/sobre"):
        html = client.get(path).text
        assets = re.findall(r'(?:href|src)="(/(?:css|js|assets)/[^"?]+)', html)
        assert assets, path
        for asset in assets:
            assert client.get(asset).status_code == 200, f"{path} -> {asset}"


def test_arquivos_antigos_da_raiz_nao_existem_mais(client):
    assert client.get("/store.js").status_code == 404
    assert client.get("/index.html").status_code == 404
