"""Entidade da tabela `customer_sessions`."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class CustomerSession(Entity):
    """Sessão de login de um cliente."""

    __table__ = "customer_sessions"

    id: UUID | None = None
    account_id: UUID | None = None
    token_hash: str | None = None
    csrf_token: str | None = None
    expires_at: datetime | None = None
    created_at: datetime | None = None
    ip_address: str | None = None
    user_agent: str | None = None
