"""Entidade da tabela `quote_requests`."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class QuoteRequest(Entity):
    """Pedido de orçamento enviado pela loja."""

    __table__ = "quote_requests"

    id: UUID | None = None
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    details: str | None = None
    status: str | None = None
    admin_notes: str | None = None
    deleted_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
