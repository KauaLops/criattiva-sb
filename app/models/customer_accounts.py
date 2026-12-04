"""Entidade da tabela `customer_accounts`."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class CustomerAccount(Entity):
    """Conta de login do cliente na loja."""

    __table__ = "customer_accounts"

    id: UUID | None = None
    customer_id: UUID | None = None
    email: str | None = None
    password_hash: str | None = None
    google_sub: str | None = None
    email_verified_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    avatar_url: str | None = None
