"""Entidade da tabela `order_events`."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class OrderEvent(Entity):
    """Mudança de status de um pedido."""

    __table__ = "order_events"

    id: int | None = None
    order_id: UUID | None = None
    admin_id: UUID | None = None
    actor_email: str | None = None
    old_status: str | None = None
    new_status: str | None = None
    note: str | None = None
    created_at: datetime | None = None
