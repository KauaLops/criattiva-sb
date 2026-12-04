"""Pix gerado no Mercado Pago e webhook de pagamentos, com a API do Mercado Pago simulada (nada sai da máquina)."""
import hashlib
import hmac

import pytest
from psycopg.types.json import Jsonb

from app.core import config
from app.core.errors import DomainError
from app.services import mercadopago
from tests.conftest import order_payload

WEBHOOK = "/api/v1/payments/mercadopago/webhook"
SECRET = "segredo-do-webhook-de-teste"
PIX_STATIC = {"methods": ["Pix", "Dinheiro"], "pixKey": "loja@exemplo.com", "pixReceiverName": "Loja", "pixCity": "Serra Branca"}


@pytest.fixture
def payments_config(db):
    """Troca a configuração de pagamentos do painel durante o teste e devolve a original no fim."""
    original = db.execute("SELECT value FROM store_settings WHERE setting_key='payments'").fetchone()

    def set_config(value):
        db.execute("UPDATE store_settings SET value=%s WHERE setting_key='payments'", (Jsonb(value),))

    yield set_config
    if original:
        set_config(original["value"])


@pytest.fixture
def mp(monkeypatch, payments_config):
    """Liga o Mercado Pago só com Access Token (Pix automático, sem cartão online) e simula a API."""
    monkeypatch.setattr(config, "MERCADOPAGO_PUBLIC_KEY", "")
    monkeypatch.setattr(config, "MERCADOPAGO_ACCESS_TOKEN", "TEST-access-token")
    monkeypatch.setattr(config, "MERCADOPAGO_WEBHOOK_SECRET", SECRET)
    payments_config({"methods": ["Pix", "Dinheiro"]})
    state = {"created": [], "payments": {}, "fail": None, "lookups": []}

    def create_payment(payload, idempotency_key, timeout=25):
        if state["fail"]:
            raise state["fail"]
        payment_id = str(5000 + len(state["created"]))
        payment = {
            "id": int(payment_id), "status": "pending", "status_detail": "pending_waiting_transfer",
            "transaction_amount": payload["transaction_amount"], "payment_method_id": payload["payment_method_id"],
            "payment_type_id": "bank_transfer", "external_reference": payload["external_reference"],
            "date_of_expiration": payload.get("date_of_expiration"),
            "point_of_interaction": {"transaction_data": {"qr_code": "00020126PIXCOPIAECOLA", "qr_code_base64": "iVBORw0KGgo=", "ticket_url": "https://mp.test/ticket"}},
        }
        state["created"].append({"payload": payload, "key": idempotency_key})
        state["payments"][payment_id] = payment
        return payment

    def get_payment(payment_id):
        state["lookups"].append(payment_id)
        if payment_id not in state["payments"]:
            raise DomainError("Pagamento não encontrado no Mercado Pago.", 404)
        return state["payments"][payment_id]

    monkeypatch.setattr(mercadopago, "create_payment", create_payment)
    monkeypatch.setattr(mercadopago, "get_payment", get_payment)
    return state


def signed_headers(payment_id: str, request_id: str = "req-123", ts: str = "1764781200", secret: str = SECRET) -> dict:
    manifest = f"id:{payment_id};request-id:{request_id};ts:{ts};"
    signature = hmac.new(secret.encode(), manifest.encode(), hashlib.sha256).hexdigest()
    return {"x-signature": f"ts={ts},v1={signature}", "x-request-id": request_id}


def notify(client, payment_id, **header_options):
    """Envia a notificação no formato do Mercado Pago: id na URL e no corpo, assinatura no cabeçalho."""
    return client.post(
        f"{WEBHOOK}?data.id={payment_id}&type=payment",
        json={"action": "payment.updated", "type": "payment", "data": {"id": str(payment_id)}, "live_mode": False},
        headers=signed_headers(str(payment_id), **header_options),
    )


def place_pix_order(client, csrf, product_id):
    response = client.post("/api/v1/public/orders", json=order_payload(product_id, payment="Pix"), headers={"x-csrf-token": csrf})
    assert response.status_code == 201, response.text
    return response.json()


def order_row(db, order_number):
    return db.execute("SELECT id,status,payment_status FROM orders WHERE order_number=%s", (order_number,)).fetchone()


def events(db, order_number):
    return db.execute(
        "SELECT e.actor_email,e.old_status,e.new_status,e.note FROM order_events e JOIN orders o ON o.id=e.order_id "
        "WHERE o.order_number=%s ORDER BY e.created_at,e.id", (order_number,),
    ).fetchall()


def test_pix_e_gerado_no_mercado_pago_e_aguarda_pagamento(client, db, make_customer, make_product, mp, monkeypatch):
    monkeypatch.setenv("PUBLIC_APP_URL", "https://loja.exemplo.com")
    csrf = make_customer()
    order = place_pix_order(client, csrf, make_product(price="42.50"))
    assert order["status"] == "aguardando_pagamento"
    assert order["pix"]["automatic"] is True
    assert order["pix"]["payload"] == "00020126PIXCOPIAECOLA"
    assert order["pix"]["qr_code"] == "data:image/png;base64,iVBORw0KGgo="
    sent = mp["created"][0]
    assert sent["payload"]["payment_method_id"] == "pix"
    assert sent["payload"]["transaction_amount"] == order["total"]
    assert sent["payload"]["external_reference"] == order["order_number"]
    assert sent["payload"]["notification_url"] == "https://loja.exemplo.com/api/v1/payments/mercadopago/webhook?source_news=webhooks"
    assert sent["key"] == f"criattiva-pix-{order['order_number']}"
    stored = db.execute("SELECT status,amount FROM card_payments").fetchone()
    assert stored["status"] == "pending"
    home = client.get("/api/v1/public/home").json()["settings"]
    assert home["pixEnabled"] is True and home["pixAutomatic"] is True


def test_webhook_confirma_o_pix_e_registra_o_historico(client, db, make_customer, make_product, mp):
    csrf = make_customer()
    order = place_pix_order(client, csrf, make_product())
    payment_id = next(iter(mp["payments"]))
    mp["payments"][payment_id].update(status="approved", status_detail="accredited")

    response = notify(client, payment_id)

    assert response.status_code == 200 and response.json() == {"received": True, "processed": True}
    row = order_row(db, order["order_number"])
    assert (row["status"], row["payment_status"]) == ("recebido", "pago")
    last = events(db, order["order_number"])[-1]
    assert (last["actor_email"], last["old_status"], last["new_status"]) == ("mercadopago", "aguardando_pagamento", "recebido")
    assert last["note"].startswith("Pix aprovado")
    assert mp["lookups"] == [payment_id]


def test_notificacao_repetida_nao_duplica_eventos(client, db, make_customer, make_product, mp):
    csrf = make_customer()
    order = place_pix_order(client, csrf, make_product())
    payment_id = next(iter(mp["payments"]))
    mp["payments"][payment_id].update(status="approved", status_detail="accredited")
    for _ in range(3):
        assert notify(client, payment_id).status_code == 200
    approved = [event for event in events(db, order["order_number"]) if event["note"].startswith("Pix aprovado")]
    assert len(approved) == 1
    assert db.execute("SELECT count(*) AS n FROM card_payments").fetchone()["n"] == 1


def test_o_corpo_da_notificacao_nao_muda_o_pedido(client, db, make_customer, make_product, mp):
    """Mesmo assinada, a notificação só diz "olhe o pagamento X"; a situação vem da consulta à API."""
    csrf = make_customer()
    order = place_pix_order(client, csrf, make_product())
    payment_id = next(iter(mp["payments"]))  # continua pendente no Mercado Pago
    response = client.post(
        f"{WEBHOOK}?data.id={payment_id}&type=payment",
        json={"type": "payment", "data": {"id": payment_id}, "status": "approved"},
        headers=signed_headers(payment_id),
    )
    assert response.status_code == 200
    assert order_row(db, order["order_number"])["payment_status"] == "pendente"


def test_assinatura_invalida_e_recusada_sem_consultar_a_api(client, db, make_customer, make_product, mp):
    csrf = make_customer()
    order = place_pix_order(client, csrf, make_product())
    payment_id = next(iter(mp["payments"]))
    mp["payments"][payment_id].update(status="approved")
    assert notify(client, payment_id, secret="outro-segredo").status_code == 401
    missing = client.post(f"{WEBHOOK}?data.id={payment_id}&type=payment", json={"type": "payment", "data": {"id": payment_id}})
    assert missing.status_code == 401
    assert mp["lookups"] == []
    assert order_row(db, order["order_number"])["payment_status"] == "pendente"


def test_assinatura_usa_o_id_da_url(client, db, make_customer, make_product, mp):
    """Uma notificação assinada para um pagamento não pode ser reaproveitada trocando o id do corpo."""
    csrf = make_customer()
    place_pix_order(client, csrf, make_product())
    payment_id = next(iter(mp["payments"]))
    response = client.post(
        f"{WEBHOOK}?data.id=999&type=payment",
        json={"type": "payment", "data": {"id": payment_id}},
        headers=signed_headers(payment_id),
    )
    assert response.status_code == 401


def test_botao_simular_do_painel_responde_200(client, mp):
    """O "Simular" do Mercado Pago manda um id de exemplo que não existe: confirmamos para ele não repetir."""
    response = notify(client, "123456")
    assert response.status_code == 200 and response.json()["processed"] is False


def test_outros_tipos_de_aviso_sao_ignorados(client, mp):
    response = client.post(f"{WEBHOOK}?data.id=77&type=merchant_order", json={"type": "merchant_order", "data": {"id": "77"}}, headers=signed_headers("77"))
    assert response.status_code == 200 and response.json()["processed"] is False
    assert mp["lookups"] == []


def test_falha_na_api_pede_nova_tentativa(client, make_customer, make_product, mp, monkeypatch):
    def unavailable(payment_id):
        raise DomainError("Não foi possível consultar o pagamento no Mercado Pago.", 503)

    monkeypatch.setattr(mercadopago, "get_payment", unavailable)
    assert notify(client, "5000").status_code == 503


def test_pix_vencido_cancela_o_pedido_e_devolve_o_estoque(client, db, make_customer, make_product, stock_of, mp):
    csrf = make_customer()
    product_id = make_product(stock=5)
    order = place_pix_order(client, csrf, product_id)
    assert stock_of(product_id) == 4
    payment_id = next(iter(mp["payments"]))
    mp["payments"][payment_id].update(status="cancelled", status_detail="expired")
    assert notify(client, payment_id).status_code == 200
    assert order_row(db, order["order_number"])["status"] == "cancelado"
    assert stock_of(product_id) == 5
    assert notify(client, payment_id).status_code == 200
    assert stock_of(product_id) == 5  # repetir o aviso não devolve o estoque duas vezes


def test_pix_pago_e_depois_devolvido(client, db, make_customer, make_product, mp):
    csrf = make_customer()
    order = place_pix_order(client, csrf, make_product())
    payment_id = next(iter(mp["payments"]))
    mp["payments"][payment_id].update(status="approved")
    notify(client, payment_id)
    mp["payments"][payment_id].update(status="refunded")
    notify(client, payment_id)
    assert order_row(db, order["order_number"])["payment_status"] == "reembolsado"


def test_valor_diferente_nao_marca_como_pago(client, db, make_customer, make_product, mp):
    csrf = make_customer()
    order = place_pix_order(client, csrf, make_product())
    payment_id = next(iter(mp["payments"]))
    mp["payments"][payment_id].update(status="approved", transaction_amount=0.01)
    notify(client, payment_id)
    assert order_row(db, order["order_number"])["payment_status"] == "pendente"
    assert "difere" in events(db, order["order_number"])[-1]["note"]


def test_falha_do_mercado_pago_usa_o_pix_estatico_quando_configurado(client, db, make_customer, make_product, mp, payments_config):
    payments_config(PIX_STATIC)
    mp["fail"] = DomainError("Não conseguimos gerar o Pix no Mercado Pago agora.", 503)
    csrf = make_customer()
    order = place_pix_order(client, csrf, make_product())
    assert order["status"] == "recebido"
    assert "automatic" not in order["pix"] and order["pix"]["pix_key"] == "loja@exemplo.com"


def test_falha_do_mercado_pago_sem_pix_estatico_nao_cria_pedido(client, db, make_customer, make_product, mp):
    mp["fail"] = DomainError("Não conseguimos gerar o Pix no Mercado Pago agora.", 503)
    csrf = make_customer()
    response = client.post("/api/v1/public/orders", json=order_payload(make_product(), payment="Pix"), headers={"x-csrf-token": csrf})
    assert response.status_code == 503
    assert db.execute("SELECT count(*) AS n FROM orders").fetchone()["n"] == 0


def test_sem_access_token_o_pix_continua_manual(client, db, make_customer, make_product, mp, monkeypatch, payments_config):
    monkeypatch.setattr(config, "MERCADOPAGO_ACCESS_TOKEN", "")
    payments_config(PIX_STATIC)
    csrf = make_customer()
    order = place_pix_order(client, csrf, make_product())
    assert order["status"] == "recebido" and mp["created"] == []
    assert notify(client, "5000").status_code == 503  # sem token não dá para consultar: o Mercado Pago tenta depois


def test_cartao_aprovado_pelo_webhook_tambem_funciona(client, db, make_customer, make_product, mp, monkeypatch, payments_config):
    monkeypatch.setattr(config, "MERCADOPAGO_PUBLIC_KEY", "TEST-public-key")
    payments_config({"methods": ["Cartão"]})
    csrf = make_customer()
    response = client.post("/api/v1/public/orders", json=order_payload(make_product(), payment="Cartão"), headers={"x-csrf-token": csrf})
    order = response.json()
    mp["payments"]["7001"] = {"id": 7001, "status": "approved", "status_detail": "accredited", "transaction_amount": order["total"],
                              "payment_method_id": "visa", "payment_type_id": "credit_card", "external_reference": order["order_number"]}
    assert notify(client, "7001").status_code == 200
    row = order_row(db, order["order_number"])
    assert (row["status"], row["payment_status"]) == ("recebido", "pago")
    assert events(db, order["order_number"])[-1]["note"].startswith("Cartão aprovado")


def test_payload_do_pix_enviado_ao_mercado_pago(monkeypatch):
    """Confere a chamada HTTP real que sairia para a API (cabeçalhos e corpo), sem rede."""
    monkeypatch.setattr(config, "MERCADOPAGO_ACCESS_TOKEN", "TEST-token")
    monkeypatch.delenv("PUBLIC_APP_URL", raising=False)
    captured = {}

    class Response:
        status_code = 201
        content = b"{}"

        @staticmethod
        def json():
            return {"id": 1, "status": "pending"}

    def fake_post(url, json, headers, timeout):
        captured.update(url=url, json=json, headers=headers, timeout=timeout)
        return Response()

    monkeypatch.setattr(mercadopago.requests, "post", fake_post)
    mercadopago.create_pix_payment(amount="10.00", order_number="CR-1", payer_email="a@b.co", payer_name="Maria da Silva")
    assert captured["url"] == "https://api.mercadopago.com/v1/payments"
    assert captured["headers"]["Authorization"] == "Bearer TEST-token"
    assert captured["headers"]["X-Idempotency-Key"] == "criattiva-pix-CR-1"
    assert captured["json"]["payer"] == {"email": "a@b.co", "first_name": "Maria", "last_name": "da Silva"}
    assert "notification_url" not in captured["json"]  # sem HTTPS público o Mercado Pago não conseguiria entregar
