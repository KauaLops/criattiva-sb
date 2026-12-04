"""Cliente mínimo da API de pagamentos do Mercado Pago.

O formulário do cartão (Card Payment Brick) roda no navegador e troca os dados do cartão por um token
de uso único. O servidor só recebe esse token e cria o pagamento com o Access Token da loja.
Documentação: https://www.mercadopago.com.br/developers/pt/reference/payments/_payments/post
"""
import hashlib
import hmac
import logging

import os

import requests

from ..core import config
from ..core.errors import DomainError

API_URL = "https://api.mercadopago.com"
TIMEOUT_SECONDS = 25
LOG = logging.getLogger("criattiva.mercadopago")


def card_payments_enabled() -> bool:
    return bool(config.MERCADOPAGO_PUBLIC_KEY and config.MERCADOPAGO_ACCESS_TOKEN)


def api_enabled() -> bool:
    """Com o Access Token a loja cria Pix no Mercado Pago e consulta pagamentos (o cartão precisa também da chave pública)."""
    return bool(config.MERCADOPAGO_ACCESS_TOKEN)


def webhook_url() -> str | None:
    """Endereço público das notificações. O Mercado Pago só envia para HTTPS.

    source_news=webhooks pede só o formato novo (Webhooks), sem a cópia no formato antigo (IPN).
    """
    public_url = os.getenv("PUBLIC_APP_URL", "").strip().rstrip("/")
    if not public_url.startswith("https://"):
        return None
    return f"{public_url}{config.API_V1_PREFIX}/payments/mercadopago/webhook?source_news=webhooks"


def _headers(idempotency_key: str | None = None) -> dict:
    headers = {"Authorization": f"Bearer {config.MERCADOPAGO_ACCESS_TOKEN}", "Content-Type": "application/json"}
    if idempotency_key:
        headers["X-Idempotency-Key"] = idempotency_key
    return headers


def create_payment(payload: dict, idempotency_key: str, timeout: int = TIMEOUT_SECONDS) -> dict:
    """Cria o pagamento. A mesma chave de idempotência nunca cobra duas vezes."""
    try:
        response = requests.post(f"{API_URL}/v1/payments", json=payload, headers=_headers(idempotency_key), timeout=timeout)
    except requests.RequestException as exc:
        LOG.warning("Falha de comunicação com o Mercado Pago ao criar pagamento.")
        raise DomainError("Não conseguimos falar com o Mercado Pago agora. Tente novamente em instantes.", 503) from exc
    data = response.json() if response.content else {}
    if response.status_code >= 500:
        LOG.warning("Mercado Pago respondeu %s ao criar pagamento.", response.status_code)
        raise DomainError("O Mercado Pago está instável agora. Tente novamente em instantes.", 503)
    if response.status_code >= 400:
        # Erros de validação do cartão (token vencido, dados incompletos) voltam como 400.
        LOG.info("Mercado Pago recusou a criação do pagamento: %s", data.get("message") or response.status_code)
        raise DomainError("Não foi possível processar o cartão. Confira os dados e tente novamente.", 400)
    return data


def create_pix_payment(*, amount, order_number: str, payer_email: str, payer_name: str = "", expires_at=None) -> dict:
    """Gera um Pix com valor fixo no Mercado Pago. A confirmação chega depois pelo webhook.

    Documentação: https://www.mercadopago.com.br/developers/pt/docs/checkout-api-payments/integration-configuration/integrate-pix
    """
    first_name, _, last_name = str(payer_name or "").strip().partition(" ")
    payload = {
        "transaction_amount": float(amount),
        "description": f"Pedido {order_number} - Criattiva.sb",
        "payment_method_id": "pix",
        "payer": {"email": payer_email, **({"first_name": first_name} if first_name else {}), **({"last_name": last_name.strip()} if last_name.strip() else {})},
        "external_reference": order_number,
    }
    if expires_at is not None:
        payload["date_of_expiration"] = expires_at.isoformat(timespec="milliseconds")
    url = webhook_url()
    if url:
        payload["notification_url"] = url
    try:
        # Mesma chave para o mesmo pedido: uma nova tentativa devolve o mesmo Pix em vez de criar outro.
        return create_payment(payload, f"criattiva-pix-{order_number}", timeout=15)
    except DomainError as error:
        raise DomainError("Não conseguimos gerar o Pix no Mercado Pago agora. Tente novamente em instantes.", error.status_code if error.status_code >= 500 else 502) from error


def get_payment(payment_id: str) -> dict:
    try:
        response = requests.get(f"{API_URL}/v1/payments/{payment_id}", headers=_headers(), timeout=TIMEOUT_SECONDS)
    except requests.RequestException as exc:
        raise DomainError("Não foi possível consultar o pagamento no Mercado Pago.", 503) from exc
    if response.status_code == 404:
        raise DomainError("Pagamento não encontrado no Mercado Pago.", 404)
    if response.status_code >= 400:
        raise DomainError("Não foi possível consultar o pagamento no Mercado Pago.", 503)
    return response.json()


def valid_webhook_signature(signature_header: str, request_id: str, data_id: str) -> bool:
    """Confere a assinatura x-signature das notificações (ts=...,v1=...).

    Sem MERCADOPAGO_WEBHOOK_SECRET configurado, aceita a notificação: o pagamento é sempre
    consultado de novo na API com o Access Token, então uma notificação falsa não muda nada.
    """
    secret = config.MERCADOPAGO_WEBHOOK_SECRET
    if not secret:
        return True
    parts = dict(part.strip().split("=", 1) for part in (signature_header or "").split(",") if "=" in part)
    ts, received = parts.get("ts"), parts.get("v1")
    if not ts or not received:
        return False
    # Formato definido pelo Mercado Pago; partes ausentes na notificação ficam de fora.
    manifest = ""
    if data_id:
        manifest += f"id:{str(data_id).lower()};"
    if request_id:
        manifest += f"request-id:{request_id};"
    manifest += f"ts:{ts};"
    expected = hmac.new(secret.encode(), manifest.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, received)
