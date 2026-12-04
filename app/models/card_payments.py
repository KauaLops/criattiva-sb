"""Entidade da tabela `card_payments`."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class CardPayment(Entity):
    """Pagamento com cartão processado pelo Mercado Pago."""

    __table__ = "card_payments"

    id: UUID | None = None
    order_id: UUID | None = None
    provider: str | None = None
    provider_payment_id: str | None = None
    status: str | None = None
    status_detail: str | None = None
    amount: Decimal | None = None
    installments: int | None = None
    payment_method_id: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
