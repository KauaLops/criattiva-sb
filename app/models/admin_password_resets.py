"""Entidade da tabela `admin_password_resets`."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class AdminPasswordReset(Entity):
    """Pedido de troca de senha de um administrador."""

    __table__ = "admin_password_resets"

    id: int | None = None
    admin_id: UUID | None = None
    token_hash: str | None = None
    expires_at: datetime | None = None
    used_at: datetime | None = None
    created_at: datetime | None = None
