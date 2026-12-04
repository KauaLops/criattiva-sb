import logging

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from ...core import config
from ...core.errors import DomainError
from ...db import pool
from ...services import mercadopago
from ...services.card_payments import CardPaymentService

router = APIRouter(tags=["Pagamentos"])
LOG = logging.getLogger("criattiva.payments")


def _notification_target(request: Request, body: dict) -> tuple[str, str]:
    """Devolve (id do pagamento, tipo do aviso).

    O Mercado Pago manda o id na URL (?data.id=...&type=payment) e repete no corpo. A assinatura é calculada
    com o id da URL, então ele tem prioridade. O formato antigo (IPN) usa ?id=...&topic=payment.
    """
    params = request.query_params
    data = body.get("data") if isinstance(body.get("data"), dict) else {}
    payment_id = str(params.get("data.id") or data.get("id") or params.get("id") or "").strip()
    topic = str(body.get("type") or body.get("topic") or params.get("type") or params.get("topic") or "").strip()
    return payment_id, topic


@router.post("/payments/mercadopago/webhook", summary="Notificações de pagamento do Mercado Pago")
async def mercadopago_webhook(request: Request):
    """Recebe o aviso de que um pagamento (Pix ou cartão) mudou e consulta a situação real na API do Mercado Pago.

    O corpo da notificação nunca é usado para mudar o pedido: só o pagamento consultado com o Access Token.
    Respostas 2xx confirmam o recebimento; 5xx fazem o Mercado Pago tentar de novo mais tarde.
    """
    try:
        body = await request.json()
    except ValueError:
        body = {}
    body = body if isinstance(body, dict) else {}
    payment_id, topic = _notification_target(request, body)
    if not mercadopago.valid_webhook_signature(request.headers.get("x-signature", ""), request.headers.get("x-request-id", ""), payment_id):
        LOG.warning("Notificação do Mercado Pago com assinatura inválida (pagamento %s).", payment_id or "-")
        return JSONResponse(status_code=401, content={"error": "Assinatura inválida."})
    if not config.MERCADOPAGO_WEBHOOK_SECRET:
        LOG.warning("MERCADOPAGO_WEBHOOK_SECRET vazio: a assinatura das notificações não está sendo conferida.")
    if topic != "payment" or not payment_id.isdigit():
        # Outros tipos de aviso (pedidos, assinaturas, chargebacks) não são usados pela loja.
        return {"received": True, "processed": False}
    if not mercadopago.api_enabled():
        LOG.warning("Notificação do pagamento %s recebida, mas MERCADOPAGO_ACCESS_TOKEN não está configurado.", payment_id)
        return JSONResponse(status_code=503, content={"received": False})
    try:
        CardPaymentService(pool).sync_from_notification(payment_id)
    except DomainError as error:
        LOG.warning("Não foi possível processar a notificação do pagamento %s: %s", payment_id, error)
        # 404 (ex.: o id de exemplo do botão "Simular") não adianta repetir; erros 5xx pedem nova tentativa.
        if error.status_code >= 500:
            return JSONResponse(status_code=503, content={"received": False})
        return {"received": True, "processed": False}
    return {"received": True, "processed": True}
