"""Entidade da tabela `customer_email_verifications`."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class CustomerEmailVerification(Entity):
    """Código de confirmação de e-mail do cliente."""

    __table__ = "customer_email_verifications"

    account_id: UUID | None = None
    code_hash: str | None = None
    expires_at: datetime | None = None
    attempts: int | None = None
    created_at: datetime | None = None
