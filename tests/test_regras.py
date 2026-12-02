"""Testes das regras de negócio que não precisam de banco."""
from decimal import Decimal

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.core.constants import image_matches_type
from app.services import rate_limit
from app.services.business_rules import validate_order_update, validate_product_payload, validate_setting
from app.services.pix import PixConfigurationError, build_pix_payload, pix_receiver, without_pix
from app.services.shipping import ShippingCalculationError, available_shipping_methods, calculate_shipping


# ---------- Andamento e pagamento dos pedidos ----------

@pytest.mark.parametrize("old,new", [("recebido", "em_producao"), ("em_producao", "enviado"), ("enviado", "concluido"), ("recebido", "cancelado")])
def test_transicoes_de_pedido_permitidas(old, new):
    validate_order_update({"status": old, "payment_status": "pendente", "payment_method": "Dinheiro"}, {"status": new})


@pytest.mark.parametrize("old,new", [("concluido", "recebido"), ("cancelado", "recebido"), ("enviado", "cancelado"), ("recebido", "concluido")])
def test_transicoes_de_pedido_bloqueadas(old, new):
    with pytest.raises(HTTPException):
        validate_order_update({"status": old, "payment_status": "pendente", "payment_method": "Dinheiro"}, {"status": new})


def test_equipe_confirma_pix_manualmente():
    validate_order_update({"status": "recebido", "payment_status": "pendente", "payment_method": "Pix"}, {"payment_status": "pago"})


def test_pagamento_reembolsado_nao_volta_para_pago():
    with pytest.raises(HTTPException):
        validate_order_update({"status": "recebido", "payment_status": "reembolsado", "payment_method": "Dinheiro"}, {"payment_status": "pago"})


# ---------- Produtos ----------

def test_produto_valido():
    validate_product_payload({"price": Decimal("10"), "compare_at_price": Decimal("15"), "images": [], "custom_options": [{"name": "Nome", "type": "text"}]})


@pytest.mark.parametrize("payload", [
    {"price": Decimal("-1")},
    {"price": Decimal("10"), "compare_at_price": Decimal("10")},
    {"price": Decimal("10"), "images": ["a"] * 13},
    {"price": Decimal("10"), "custom_options": [{"name": "Cor", "type": "select", "options": []}]},
    {"price": Decimal("10"), "custom_options": [{"name": "Cor"}, {"name": "cor"}]},
    {"price": Decimal("10"), "custom_options": [{"name": "Cor", "type": "arquivo"}]},
])
def test_produto_invalido(payload):
    with pytest.raises(HTTPException):
        validate_product_payload(payload)


# ---------- Configurações ----------

def test_menu_rejeita_link_javascript():
    with pytest.raises(HTTPException):
        validate_setting("header_menu", {"items": [{"label": "Oi", "url": "javascript:alert(1)"}]})


def test_menu_aceita_links_normais():
    validate_setting("header_menu", {"items": [{"label": "Produtos", "url": "/#produtos"}, {"label": "Insta", "url": "https://instagram.com/x"}]})


def test_formas_de_pagamento_duplicadas():
    with pytest.raises(HTTPException):
        validate_setting("payments", {"methods": ["Pix", "pix"]})


# ---------- Frete ----------

def test_busca_na_loja_nao_tem_frete():
    quote = calculate_shipping({"zip": "00000000"}, {}, "Busca na Loja")
    assert quote["fee"] == Decimal("0.00")


def test_frete_mesma_cidade():
    quote = calculate_shipping({"zip": "58580-111"}, {"originZip": "58580000"}, "Entrega a domicílio")
    assert quote["fee"] == Decimal("2.00")
    assert quote["city"] == "Serra Branca"


def test_frete_outra_cidade_por_distancia():
    quote = calculate_shipping({"zip": "58400000"}, {"originZip": "58580000"}, "Entrega a domicílio")
    # Distância estimada = linha reta x 1,25; acima de 40 km soma R$ 0,50 por km.
    expected = (Decimal("8.00") + (Decimal(str(float(quote["distance_km"]))) - 40) * Decimal("0.50"))
    assert quote["distance_km"] > 40
    assert abs(quote["fee"] - expected) <= Decimal("0.05")


def test_frete_cep_invalido():
    with pytest.raises(ShippingCalculationError):
        calculate_shipping({"zip": "123"}, {}, "Entrega a domicílio")


def test_frete_sem_coordenadas_pede_contato():
    with pytest.raises(ShippingCalculationError):
        calculate_shipping({"zip": "58300000"}, {"originZip": "58580000"}, "Entrega a domicílio")


def test_formas_de_entrega_padrao():
    assert available_shipping_methods({}) == ["Entrega a domicílio", "Busca na Loja"]
    assert available_shipping_methods({"methods": ["Busca na Loja"]}) == ["Entrega a domicílio", "Busca na Loja"]


# ---------- Pix ----------

def _crc16(payload: str) -> str:
    crc = 0xFFFF
    for byte in payload.encode("ascii"):
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return f"{crc:04X}"


def test_codigo_pix_copia_e_cola():
    payload = build_pix_payload("loja@exemplo.com", "Loja Criattiva", "Serra Branca", Decimal("72.5"), "CR-20261201-ABC123")
    assert payload.startswith("000201")
    assert "br.gov.bcb.pix" in payload
    assert "540572.50" in payload  # valor com frete, duas casas
    assert "5914LOJA CRIATTIVA" in payload
    assert payload[-4:] == _crc16(payload[:-4])


@pytest.mark.parametrize("key,name,city,amount", [
    ("", "Loja", "Cidade", Decimal("10")),
    ("chave com espaco", "Loja", "Cidade", Decimal("10")),
    ("loja@exemplo.com", "Loja", "Cidade", Decimal("0")),
    ("loja@exemplo.com", "Um nome muito grande para o pix", "Cidade", Decimal("10")),
])
def test_pix_invalido(key, name, city, amount):
    with pytest.raises(PixConfigurationError):
        build_pix_payload(key, name, city, amount, "CR-1")


def test_recebedor_pix_vem_so_da_configuracao():
    assert pix_receiver({}) is None
    assert pix_receiver(None) is None
    assert pix_receiver({"pixKey": "loja@exemplo.com", "pixReceiverName": "Loja"}) is None
    assert pix_receiver({"pixKey": "loja@exemplo.com", "pixReceiverName": "Loja", "pixCity": "Serra Branca"}) == {
        "key": "loja@exemplo.com", "name": "Loja", "city": "Serra Branca"}


def test_remover_pix_da_lista():
    assert without_pix(["PIX", "Cartão", {"name": "Pix"}], ["Dinheiro"]) == ["Cartão"]
    assert without_pix(["Pix"], ["Cartão", "Dinheiro"]) == ["Cartão", "Dinheiro"]


# ---------- Imagens ----------

def test_assinatura_das_imagens():
    assert image_matches_type(b"\xff\xd8\xff\xe0resto", "image/jpeg")
    assert image_matches_type(b"\x89PNG\r\n\x1a\nresto", "image/png")
    assert image_matches_type(b"GIF89aresto", "image/gif")
    assert image_matches_type(b"RIFF\x00\x00\x00\x00WEBPVP8 ", "image/webp")
    assert not image_matches_type(b"<html><script>alert(1)</script>", "image/png")
    assert not image_matches_type(b"\x89PNG\r\n\x1a\n", "image/jpeg")


# ---------- Limite de tentativas ----------

def _request(ip):
    return Request({"type": "http", "method": "POST", "path": "/", "headers": [], "client": (ip, 1234)})


def test_limite_de_tentativas_por_ip():
    limit, _window = rate_limit.RATE_WINDOWS["login"]
    for _ in range(limit):
        rate_limit.rate_check(_request("1.1.1.1"), "login")
    with pytest.raises(HTTPException) as error:
        rate_limit.rate_check(_request("1.1.1.1"), "login")
    assert error.value.status_code == 429
    rate_limit.rate_check(_request("2.2.2.2"), "login")


def test_limite_de_tentativas_limpa_entradas_antigas(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(rate_limit.time, "monotonic", lambda: now[0])
    rate_limit.rate_check(_request("3.3.3.3"), "login")
    now[0] += 60 * 60
    rate_limit._purge_expired(now[0])
    assert ("login", "3.3.3.3") not in rate_limit._rate_hits
