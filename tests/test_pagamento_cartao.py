"""Pagamento com cartão pelo Mercado Pago, com a API do Mercado Pago simulada (nenhuma chamada sai da máquina)."""
import hashlib
import hmac

import pytest

from app.core import config
from app.services import mercadopago
from tests.conftest import order_payload

CARD_FORM = {
    "token": "ff8080814c11e237014c1ff593b57b4d",
    "payment_method_id": "visa",
    "issuer_id": "25",
    "installments": 1,
    "payer": {"email": "cliente@exemplo.com", "identification": {"type": "CPF", "number": "123.456.789-09"}},
}


@pytest.fixture
def mp(monkeypatch):
    """Liga o cartão online e simula a API do Mercado Pago, guardando o que foi enviado."""
    monkeypatch.setattr(config, "MERCADOPAGO_PUBLIC_KEY", "TEST-public-key")
    monkeypatch.setattr(config, "MERCADOPAGO_ACCESS_TOKEN", "TEST-access-token")
    monkeypatch.setattr(config, "MERCADOPAGO_WEBHOOK_SECRET", "")
    state = {"calls": [], "next": {"status": "approved", "status_detail": "accredited"}, "payments": {}}

    def create_payment(payload, idempotency_key):
        payment_id = str(1000 + len(state["calls"]))
        payment = {"id": int(payment_id), "transaction_amount": payload["transaction_amount"], "installments": payload["installments"],
                   "payment_method_id": payload["payment_method_id"], "external_reference": payload["external_reference"], **state["next"]}
        state["calls"].append({"payload": payload, "key": idempotency_key})
        state["payments"][payment_id] = payment
        return payment

    monkeypatch.setattr(mercadopago, "create_payment", create_payment)
    monkeypatch.setattr(mercadopago, "get_payment", lambda payment_id: state["payments"][payment_id])
    return state


def place_card_order(client, csrf, product_id):
    response = client.post("/api/v1/public/orders", json=order_payload(product_id, payment="Cartão"), headers={"x-csrf-token": csrf})
    assert response.status_code == 201, response.text
    return response.json()


def pay(client, csrf, order_id, form=None):
    return client.post(f"/api/v1/public/orders/{order_id}/card-payment", json=form or CARD_FORM, headers={"x-csrf-token": csrf})


def order_row(db, order_number):
    return db.execute("SELECT status,payment_status,total FROM orders WHERE order_number=%s", (order_number,)).fetchone()


def test_sem_chaves_o_cartao_continua_combinado_com_a_loja(client, make_customer, make_product, monkeypatch):
    monkeypatch.setattr(config, "MERCADOPAGO_PUBLIC_KEY", "")
    csrf = make_customer()
    order = place_card_order(client, csrf, make_product())
    assert order["status"] == "recebido" and "card" not in order
    assert client.get("/api/v1/public/home").json()["settings"]["cardOnline"] is False


def test_pedido_com_cartao_aguarda_pagamento_e_entrega_a_chave_publica(client, make_customer, make_product, mp):
    csrf = make_customer()
    order = place_card_order(client, csrf, make_product(price="35.00"))
    assert order["status"] == "aguardando_pagamento"
    assert order["card"] == {"public_key": "TEST-public-key", "amount": order["total"], "order_id": str(order["id"])}
    assert client.get("/api/v1/public/home").json()["settings"]["cardOnline"] is True


def test_cartao_aprovado_marca_o_pedido_como_pago(client, db, make_customer, make_product, mp):
    csrf = make_customer()
    order = place_card_order(client, csrf, make_product(price="35.00"))
    response = pay(client, csrf, order["id"])
    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    row = order_row(db, order["order_number"])
    assert (row["status"], row["payment_status"]) == ("recebido", "pago")
    sent = mp["calls"][0]
    # O valor cobrado vem do banco, não do navegador; o documento vai só com números.
    assert sent["payload"]["transaction_amount"] == float(row["total"])
    assert sent["payload"]["external_reference"] == order["order_number"]
    assert sent["payload"]["payer"]["identification"] == {"type": "CPF", "number": "12345678909"}
    assert sent["key"].startswith(f"criattiva-{order['id']}-")
    stored = db.execute("SELECT status,amount FROM card_payments").fetchone()
    assert stored["status"] == "approved"


def test_cartao_recusado_explica_o_motivo_e_permite_tentar_de_novo(client, db, make_customer, make_product, mp):
    csrf = make_customer()
    order = place_card_order(client, csrf, make_product())
    mp["next"] = {"status": "rejected", "status_detail": "cc_rejected_insufficient_amount"}
    response = pay(client, csrf, order["id"])
    assert response.status_code == 402
    assert "limite" in response.json()["error"]
    assert order_row(db, order["order_number"])["payment_status"] == "pendente"
    mp["next"] = {"status": "approved", "status_detail": "accredited"}
    assert pay(client, csrf, order["id"], {**CARD_FORM, "token": "outro-token-123456"}).json()["status"] == "approved"
    assert order_row(db, order["order_number"])["payment_status"] == "pago"


def test_pedido_pago_nao_e_cobrado_de_novo(client, make_customer, make_product, mp):
    csrf = make_customer()
    order = place_card_order(client, csrf, make_product())
    assert pay(client, csrf, order["id"]).status_code == 200
    again = pay(client, csrf, order["id"], {**CARD_FORM, "token": "outro-token-123456"})
    assert again.status_code == 409
    assert len(mp["calls"]) == 1


def test_cliente_nao_paga_pedido_de_outra_pessoa(client, make_customer, make_product, mp):
    csrf = make_customer()
    order = place_card_order(client, csrf, make_product())
    client.cookies.clear()
    other_csrf = make_customer(email="outra@exemplo.com")
    assert pay(client, other_csrf, order["id"]).status_code == 404
    assert mp["calls"] == []


def test_pagamento_exige_login_e_csrf(client, make_customer, make_product, mp):
    csrf = make_customer()
    order = place_card_order(client, csrf, make_product())
    assert client.post(f"/api/v1/public/orders/{order['id']}/card-payment", json=CARD_FORM).status_code == 403
    client.cookies.clear()
    assert pay(client, csrf, order["id"]).status_code == 401


@pytest.mark.parametrize("change,message", [
    ({"token": ""}, "dados do cartão"),
    ({"installments": 0}, "parcelas"),
    ({"installments": 13}, "parcelas"),
    ({"payer": {"email": "x", "identification": {"type": "CPF", "number": "12345678909"}}}, "e-mail"),
    ({"payer": {"email": "a@b.co", "identification": {"type": "RG", "number": "1"}}}, "CPF ou CNPJ"),
])
def test_dados_invalidos_do_formulario(client, make_customer, make_product, mp, change, message):
    csrf = make_customer()
    order = place_card_order(client, csrf, make_product())
    response = pay(client, csrf, order["id"], {**CARD_FORM, **change})
    assert response.status_code == 400 and message in response.json()["error"]
    assert mp["calls"] == []


def test_pagamento_em_analise_e_aprovado_depois_pela_notificacao(client, db, make_customer, make_product, mp):
    csrf = make_customer()
    order = place_card_order(client, csrf, make_product())
    mp["next"] = {"status": "in_process", "status_detail": "pending_contingency"}
    assert pay(client, csrf, order["id"]).json()["status"] == "in_process"
    assert order_row(db, order["order_number"])["status"] == "aguardando_pagamento"
    payment_id = next(iter(mp["payments"]))
    mp["payments"][payment_id].update(status="approved", status_detail="accredited")
    response = client.post("/api/v1/payments/mercadopago/webhook", json={"type": "payment", "data": {"id": payment_id}})
    assert response.status_code == 200
    row = order_row(db, order["order_number"])
    assert (row["status"], row["payment_status"]) == ("recebido", "pago")
    # Notificação repetida não duplica nada.
    client.post("/api/v1/payments/mercadopago/webhook", json={"type": "payment", "data": {"id": payment_id}})
    assert db.execute("SELECT count(*) AS n FROM card_payments").fetchone()["n"] == 1


def test_notificacao_com_valor_diferente_nao_marca_como_pago(client, db, make_customer, make_product, mp):
    csrf = make_customer()
    order = place_card_order(client, csrf, make_product())
    mp["next"] = {"status": "in_process", "status_detail": "pending_contingency"}
    pay(client, csrf, order["id"])
    payment_id = next(iter(mp["payments"]))
    mp["payments"][payment_id].update(status="approved", transaction_amount=0.01)
    client.post("/api/v1/payments/mercadopago/webhook", json={"type": "payment", "data": {"id": payment_id}})
    assert order_row(db, order["order_number"])["payment_status"] == "pendente"


def test_notificacao_com_assinatura_invalida_e_recusada(client, monkeypatch, mp):
    monkeypatch.setattr(config, "MERCADOPAGO_WEBHOOK_SECRET", "segredo-do-webhook")
    response = client.post("/api/v1/payments/mercadopago/webhook", json={"type": "payment", "data": {"id": "123"}},
                           headers={"x-signature": "ts=1,v1=errado", "x-request-id": "abc"})
    assert response.status_code == 401


def test_assinatura_valida_do_webhook(monkeypatch):
    monkeypatch.setattr(config, "MERCADOPAGO_WEBHOOK_SECRET", "segredo-do-webhook")
    manifest = "id:123;request-id:abc;ts:1700000000;"
    signature = hmac.new(b"segredo-do-webhook", manifest.encode(), hashlib.sha256).hexdigest()
    assert mercadopago.valid_webhook_signature(f"ts=1700000000,v1={signature}", "abc", "123")
    assert not mercadopago.valid_webhook_signature(f"ts=1700000001,v1={signature}", "abc", "123")
