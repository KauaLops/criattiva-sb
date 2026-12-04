"""Entidade da tabela `customers`."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class Customer(Entity):
    """Dados de contato do cliente."""

    __table__ = "customers"

    id: UUID | None = None
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    address: Any | None = None
    deleted_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
