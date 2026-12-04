"""Entidade da tabela `admin_sessions`."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class AdminSession(Entity):
    """Sessão de login de um administrador."""

    __table__ = "admin_sessions"

    id: UUID | None = None
    admin_id: UUID | None = None
    token_hash: str | None = None
    csrf_token: str | None = None
    expires_at: datetime | None = None
    created_at: datetime | None = None
    ip_address: str | None = None
    user_agent: str | None = None
