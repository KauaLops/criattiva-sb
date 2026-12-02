"""Testes das camadas do checkout: DTOs, regras do serviço e concorrência no estoque."""
import threading
from decimal import Decimal

import pytest

from app.core.errors import DomainError
from app.schemas.orders import CheckoutRequest, OrderLine
from app.services.checkout import allowed_payment_methods, allowed_shipping_methods, validate_customizations

PRODUCT = "6f1c1d4e-1111-4a8b-9c2d-000000000001"


def payload(**changes):
    body = {
        "customer": {"name": "Ana", "phone": "83999990000", "address": {"street": "Rua A", "city": "Serra Branca", "zip": "58580111"}},
        "items": [{"id": PRODUCT, "quantity": 2}],
        "paymentMethod": "Dinheiro",
        "shippingMethod": "Busca na Loja",
    }
    body.update(changes)
    return body


# ---------- DTO do checkout ----------

def test_dto_valido_usa_email_da_conta():
    request = CheckoutRequest.from_payload(payload(), account_email="ana@exemplo.com")
    assert request.customer.email == "ana@exemplo.com"
    assert request.quantities == {PRODUCT: 2}


def test_dto_soma_quantidades_do_mesmo_produto():
    items = [{"id": PRODUCT, "quantity": 30}, {"id": PRODUCT, "quantity": 30}]
    with pytest.raises(DomainError, match="50 unidades"):
        CheckoutRequest.from_payload(payload(items=items), "ana@exemplo.com")


@pytest.mark.parametrize("changes,message", [
    ({"customer": "texto"}, "Dados do cliente inválidos."),
    ({"customer": {"name": "Ana", "phone": "1", "address": "texto"}}, "Endereço inválido."),
    ({"customer": {"name": "", "phone": "1", "address": {"street": "R", "city": "C"}}}, "Informe um nome"),
    ({"customer": {"name": "Ana", "phone": "", "address": {"street": "R", "city": "C"}}}, "telefone"),
    ({"customer": {"name": "Ana", "phone": "1", "address": {"street": "", "city": "C"}}}, "rua e a cidade"),
    ({"items": []}, "itens do carrinho"),
    ({"items": [{"id": "nao-e-uuid", "quantity": 1}]}, "itens do carrinho é inválido"),
    ({"items": [{"id": PRODUCT, "quantity": 0}]}, "itens do carrinho é inválido"),
    ({"items": [{"id": PRODUCT, "quantity": 1}] * 31}, "itens do carrinho"),
])
def test_dto_invalido(changes, message):
    with pytest.raises(DomainError, match=message):
        CheckoutRequest.from_payload(payload(**changes), "ana@exemplo.com")


def test_linha_do_pedido():
    line = OrderLine(PRODUCT, "Caneca", "caneca", 3, Decimal("12.50"), False, {})
    assert line.line_total == Decimal("37.50")
    assert line.to_json()["line_total"] == 37.5


# ---------- Formas de pagamento e entrega ----------

PIX_OK = {"pixKey": "loja@exemplo.com", "pixReceiverName": "Loja", "pixCity": "Serra Branca"}


@pytest.mark.parametrize("config,expected", [
    (None, ["Cartão", "Dinheiro"]),
    ({"methods": ["Pix", "Cartão"], **PIX_OK}, ["Pix", "Cartão"]),
    ({"methods": ["Pix", "Cartão"]}, ["Cartão"]),
    ({"methods": ["A combinar"], **PIX_OK}, ["Pix", "Cartão", "Dinheiro"]),
    ({"methods": ["Entrega a domicílio", "Dinheiro"]}, ["Dinheiro"]),
    ({"methods": []}, ["Cartão", "Dinheiro"]),
])
def test_formas_de_pagamento(config, expected):
    assert allowed_payment_methods(config) == expected


def test_formas_de_entrega_ignoram_pagamentos():
    assert allowed_shipping_methods({"methods": ["Pix", "Busca na Loja"]}) == ["Busca na Loja"]


# ---------- Personalização ----------

def test_personalizacao_select():
    product = {"title": "Caneca", "custom_options": [{"name": "Cor", "type": "select", "options": ["Azul", "Rosa"]}]}
    assert validate_customizations(product, {"Cor": "Azul"}) == {"Cor": "Azul"}
    with pytest.raises(DomainError, match="não está disponível"):
        validate_customizations(product, {"Cor": "Verde"})
    with pytest.raises(DomainError, match="não é válida"):
        validate_customizations(product, {"Tamanho": "G"})


def test_personalizacao_opcional():
    product = {"title": "Caneca", "custom_options": [{"name": "Frase", "required": False}]}
    assert validate_customizations(product, {}) == {}


# ---------- Concorrência ----------

def test_dois_clientes_pela_ultima_unidade(database, client, make_product, stock_of, db):
    """Duas compras simultâneas da última unidade: só uma pode ser aceita."""
    from app.db import pool
    from app.services.checkout import CheckoutService

    product = make_product(stock=1)
    customer_id = db.execute("INSERT INTO customers(name,email) VALUES('X','x@exemplo.com') RETURNING id").fetchone()["id"]
    request = CheckoutRequest.from_payload(payload(items=[{"id": product, "quantity": 1}]), "x@exemplo.com")
    results, barrier = [], threading.Barrier(2)

    def buy():
        barrier.wait()
        try:
            CheckoutService(pool).place_order(request, customer_id)
            results.append("ok")
        except DomainError as error:
            results.append(error.message)

    threads = [threading.Thread(target=buy) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(results) == ["Estoque insuficiente para Caneca personalizada.", "ok"]
    assert stock_of(product) == 0
