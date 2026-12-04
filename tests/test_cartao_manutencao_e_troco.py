"""Cartão em manutenção (CARD_PAYMENTS_MAINTENANCE) e troco no pagamento em dinheiro."""
from decimal import Decimal

import pytest

from app.core import config
from app.core.errors import DomainError
from app.schemas.orders import _parse_cash_change
from tests.conftest import order_payload


@pytest.fixture
def cartao_em_manutencao(monkeypatch):
    monkeypatch.setattr(config, "CARD_PAYMENTS_MAINTENANCE", True)


def _order(client, csrf, product_id, **extra):
    body = order_payload(product_id, payment=extra.pop("payment", "Dinheiro"))
    body.update(extra)
    return client.post("/api/v1/public/orders", json=body, headers={"x-csrf-token": csrf})


def test_com_cartao_em_manutencao_o_pedido_e_recusado(client, db, make_customer, make_product, cartao_em_manutencao, monkeypatch):
    monkeypatch.setattr(config, "MERCADOPAGO_PUBLIC_KEY", "TEST-public-key")
    monkeypatch.setattr(config, "MERCADOPAGO_ACCESS_TOKEN", "TEST-access-token")
    settings = client.get("/api/v1/public/home").json()["settings"]
    assert settings["cardMaintenance"] is True and settings["cardOnline"] is False
    csrf = make_customer()
    product_id = make_product()
    response = _order(client, csrf, product_id, payment="Cartão")
    assert response.status_code == 400 and "manutenção" in response.json()["error"]
    assert db.execute("SELECT count(*) AS n FROM orders").fetchone()["n"] == 0
    assert db.execute("SELECT stock FROM products WHERE id=%s", (product_id,)).fetchone()["stock"] == 5
    # As outras formas de pagamento continuam normais.
    assert _order(client, csrf, product_id, payment="Dinheiro").status_code == 201


def test_pagar_pedido_com_cartao_tambem_fica_bloqueado(client, make_customer, cartao_em_manutencao):
    csrf = make_customer()
    response = client.post("/api/v1/public/orders/00000000-0000-0000-0000-000000000000/card-payment", json={}, headers={"x-csrf-token": csrf})
    assert response.status_code == 503 and "manutenção" in response.json()["error"]


def test_dinheiro_com_troco_fica_no_pedido_e_no_historico(client, db, make_customer, make_product):
    csrf = make_customer()
    response = _order(client, csrf, make_product(), cashChangeFor="100,00")
    assert response.status_code == 201, response.text
    order = db.execute("SELECT id,delivery FROM orders WHERE order_number=%s", (response.json()["order_number"],)).fetchone()
    assert order["delivery"]["cash_change_for"] == 100.0
    note = db.execute("SELECT note FROM order_events WHERE order_id=%s", (order["id"],)).fetchone()["note"]
    assert "troco para R$ 100,00" in note


def test_dinheiro_sem_troco(client, db, make_customer, make_product):
    csrf = make_customer()
    response = _order(client, csrf, make_product(), cashChangeFor="")
    assert response.status_code == 201
    order = db.execute("SELECT id,delivery FROM orders WHERE order_number=%s", (response.json()["order_number"],)).fetchone()
    assert "cash_change_for" in order["delivery"] and order["delivery"]["cash_change_for"] is None
    assert "sem troco" in db.execute("SELECT note FROM order_events WHERE order_id=%s", (order["id"],)).fetchone()["note"]


def test_troco_menor_que_o_total_e_recusado(client, make_customer, make_product):
    csrf = make_customer()
    response = _order(client, csrf, make_product(), cashChangeFor="5")
    assert response.status_code == 400 and "maior que o total" in response.json()["error"]


def test_troco_so_vale_para_dinheiro(client, db, make_customer, make_product):
    csrf = make_customer()
    response = _order(client, csrf, make_product(), payment="Cartão", cashChangeFor="100")
    assert response.status_code == 201
    delivery = db.execute("SELECT delivery FROM orders WHERE order_number=%s", (response.json()["order_number"],)).fetchone()["delivery"]
    assert "cash_change_for" not in delivery


@pytest.mark.parametrize(
    "value, expected",
    [(None, None), ("", None), ("50", Decimal("50.00")), ("50,5", Decimal("50.50")), ("R$ 1.050,00", Decimal("1050.00")), (20, Decimal("20.00"))],
)
def test_leitura_do_valor_do_troco(value, expected):
    assert _parse_cash_change(value) == expected


@pytest.mark.parametrize("value", ["abc", "-10", True, "1e9", "NaN"])
def test_valor_do_troco_invalido(value):
    with pytest.raises(DomainError):
        _parse_cash_change(value)
