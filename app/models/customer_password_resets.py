"""Entidade da tabela `customer_password_resets`."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class CustomerPasswordReset(Entity):
    """Código de troca de senha do cliente."""

    __table__ = "customer_password_resets"

    account_id: UUID | None = None
    code_hash: str | None = None
    expires_at: datetime | None = None
    attempts: int | None = None
    created_at: datetime | None = None
