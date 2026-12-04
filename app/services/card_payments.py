"""Pagamento com cartão: cobra o pedido no Mercado Pago e mantém o pedido em dia com a situação do pagamento.

O valor cobrado sempre vem do pedido no banco, nunca do navegador. O pedido fica bloqueado (FOR UPDATE)
durante a cobrança, para que dois cliques não gerem duas cobranças.
"""
import hashlib
import logging
import unicodedata
from decimal import Decimal

from ..core import config
from ..core.errors import DomainError
from ..repositories.card_payments import CardPaymentRepository
from ..repositories.orders import OrderRepository
from ..schemas.card_payments import CardPaymentRequest
from . import mercadopago

LOG = logging.getLogger("criattiva.card_payments")
AWAITING = "aguardando_pagamento"
REFUND_STATUSES = {"refunded", "charged_back"}
REJECTION_MESSAGES = {
    "cc_rejected_insufficient_amount": "O cartão não tem limite suficiente para este valor.",
    "cc_rejected_bad_filled_security_code": "Confira o código de segurança do cartão.",
    "cc_rejected_bad_filled_date": "Confira a data de validade do cartão.",
    "cc_rejected_bad_filled_card_number": "Confira o número do cartão.",
    "cc_rejected_bad_filled_other": "Confira os dados do cartão.",
    "cc_rejected_call_for_authorize": "O banco pediu para você autorizar este pagamento. Fale com o banco e tente de novo.",
    "cc_rejected_card_disabled": "O cartão está bloqueado. Fale com o banco ou use outro cartão.",
    "cc_rejected_duplicated_payment": "Já existe um pagamento igual a este. Confira seus pedidos antes de tentar de novo.",
    "cc_rejected_high_risk": "O pagamento foi recusado por segurança. Tente outro cartão ou pague com Pix.",
    "cc_rejected_max_attempts": "Você atingiu o limite de tentativas com este cartão. Use outro cartão.",
}
DEFAULT_REJECTION = "O pagamento foi recusado. Tente outro cartão ou outra forma de pagamento."


def is_card_method(name) -> bool:
    plain = unicodedata.normalize("NFKD", str(name or "")).encode("ascii", "ignore").decode("ascii").strip().casefold()
    return plain.startswith("cartao")


def card_checkout_info(order: dict) -> dict:
    """O que o navegador precisa para abrir o formulário do cartão depois de criar o pedido."""
    return {"public_key": config.MERCADOPAGO_PUBLIC_KEY, "amount": float(order["total"]), "order_id": str(order["id"])}


def _same_amount(paid, total) -> bool:
    return Decimal(str(paid)).quantize(Decimal("0.01")) == Decimal(str(total)).quantize(Decimal("0.01"))


class CardPaymentService:
    def __init__(self, pool):
        self.pool = pool

    def pay(self, order_id, customer_id, request: CardPaymentRequest) -> dict:
        if not mercadopago.card_payments_enabled():
            raise DomainError("O pagamento com cartão pela loja não está disponível.", 503)
        with self.pool.connection() as connection, connection.transaction():
            payments = CardPaymentRepository(connection)
            try:
                order = payments.lock_customer_order(order_id, customer_id)
            except ValueError:
                order = None
            if not order:
                raise DomainError("Pedido não encontrado.", 404)
            if not is_card_method(order["payment_method"]):
                raise DomainError("Este pedido não é pago com cartão.")
            if order["payment_status"] == "pago" or payments.has_approved_payment(order["id"]):
                raise DomainError("Este pedido já está pago.", 409)
            if order["status"] != AWAITING:
                raise DomainError("Este pedido não está aguardando pagamento.", 409)

            payment = mercadopago.create_payment(self._payload(order, request), self._idempotency_key(order, request))
            self._apply(connection, order, payment)
        status = payment.get("status")
        if status == "approved":
            return {"status": "approved", "message": "Pagamento aprovado! Seu pedido já está com a nossa equipe.", "order_number": order["order_number"]}
        if status in {"in_process", "pending", "authorized"}:
            return {"status": "in_process", "message": "O pagamento está em análise. Avisaremos assim que for aprovado.", "order_number": order["order_number"]}
        raise DomainError(REJECTION_MESSAGES.get(payment.get("status_detail"), DEFAULT_REJECTION), 402)

    def sync_from_notification(self, payment_id: str) -> None:
        """Atualiza o pedido a partir do pagamento consultado na API (nunca do corpo da notificação)."""
        payment = mercadopago.get_payment(payment_id)
        reference = str(payment.get("external_reference") or "")
        if not reference:
            LOG.info("Pagamento %s do Mercado Pago sem pedido da loja (external_reference vazio).", payment_id)
            return
        with self.pool.connection() as connection, connection.transaction():
            order = CardPaymentRepository(connection).lock_order_by_number(reference)
            if not order:
                LOG.info("Pagamento %s aponta para o pedido %s, que não existe na loja.", payment_id, reference)
                return
            apply_payment(connection, order, payment)

    @staticmethod
    def _payload(order: dict, request: CardPaymentRequest) -> dict:
        payload = {
            "transaction_amount": float(order["total"]),
            "token": request.token,
            "description": f"Pedido {order['order_number']} - Criattiva.sb",
            "installments": request.installments,
            "payment_method_id": request.payment_method_id,
            "payer": {"email": request.payer_email, "identification": {"type": request.document_type, "number": request.document_number}},
            "external_reference": order["order_number"],
            "statement_descriptor": "CRIATTIVA",
        }
        if request.issuer_id:
            payload["issuer_id"] = int(request.issuer_id)
        notification_url = mercadopago.webhook_url()
        if notification_url:
            # O Mercado Pago só envia notificações para endereços HTTPS públicos.
            payload["notification_url"] = notification_url
        return payload

    @staticmethod
    def _idempotency_key(order: dict, request: CardPaymentRequest) -> str:
        # Cada token só pode ser usado uma vez; a chave repete se o mesmo envio chegar duas vezes.
        return f"criattiva-{order['id']}-{hashlib.sha256(request.token.encode()).hexdigest()[:24]}"

    @staticmethod
    def _apply(connection, order: dict, payment: dict) -> None:
        apply_payment(connection, order, payment)


def _method_label(payment: dict) -> str:
    return "Pix" if payment.get("payment_method_id") == "pix" or payment.get("payment_type_id") == "bank_transfer" else "Cartão"


def apply_payment(connection, order: dict, payment: dict) -> None:
    """Leva a situação do pagamento (cartão ou Pix) para o pedido e registra o histórico.

    Idempotente: a mesma situação do mesmo pagamento só é aplicada uma vez, por mais que a notificação se repita.
    Deve rodar dentro da transação que bloqueou o pedido (FOR UPDATE).
    """
    payments, orders = CardPaymentRepository(connection), OrderRepository(connection)
    previous = payments.save(order["id"], payment)
    status, detail = payment.get("status"), payment.get("status_detail") or ""
    if previous == status:
        return  # notificação repetida: nada mudou desde a última vez
    label = _method_label(payment)
    reference = f"pagamento {payment.get('id')} no Mercado Pago"
    if status == "approved":
        if not _same_amount(payment.get("transaction_amount") or 0, order["total"]):
            LOG.warning("Pagamento %s aprovado com valor diferente do pedido %s.", payment.get("id"), order["order_number"])
            orders.insert_event(order["id"], "mercadopago", order["status"], order["status"], f"Valor aprovado difere do total: confira o {reference}.")
            return
        if order["payment_status"] != "pago":
            new_status = "recebido" if order["status"] == AWAITING else order["status"]
            payments.set_order_payment(order["id"], status=new_status, payment_status="pago")
            orders.insert_event(order["id"], "mercadopago", order["status"], new_status, f"{label} aprovado: {reference}.")
    elif status in REFUND_STATUSES and order["payment_status"] == "pago":
        payments.set_order_payment(order["id"], status=order["status"], payment_status="reembolsado")
        orders.insert_event(order["id"], "mercadopago", order["status"], order["status"], f"Pagamento devolvido ({status}): {reference}.")
    elif status == "cancelled" and label == "Pix" and order["status"] == AWAITING and order["payment_status"] != "pago":
        # Pix vencido sem pagamento: cancela o pedido e devolve o estoque reservado.
        payments.set_order_payment(order["id"], status="cancelado", payment_status=order["payment_status"])
        orders.return_stock(order.get("items") or [])
        orders.insert_event(order["id"], "mercadopago", order["status"], "cancelado", f"Pix vencido sem pagamento ({detail or 'cancelado'}): {reference}.")
    elif status == "rejected":
        orders.insert_event(order["id"], "mercadopago", order["status"], order["status"], f"{label} recusado ({detail or 'sem detalhe'}): {reference}.")
    elif status in {"in_process", "pending", "authorized"}:
        orders.insert_event(order["id"], "mercadopago", order["status"], order["status"], f"Pagamento em análise: {reference}.")
