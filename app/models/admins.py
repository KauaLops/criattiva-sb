"""Entidade da tabela `admins`."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class Admin(Entity):
    """Administrador do painel."""

    __table__ = "admins"

    id: UUID | None = None
    name: str | None = None
    email: str | None = None
    password_hash: str | None = None
    role: str | None = None
    active: bool | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
