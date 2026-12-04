"""Entidade da tabela `orders`."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class Order(Entity):
    """Pedido feito na loja."""

    __table__ = "orders"

    id: UUID | None = None
    order_number: str | None = None
    customer_id: UUID | None = None
    customer_name: str | None = None
    customer_email: str | None = None
    status: str | None = None
    payment_status: str | None = None
    payment_method: str | None = None
    total: Decimal | None = None
    items: Any | None = None
    delivery: Any | None = None
    notes: str | None = None
    deleted_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
