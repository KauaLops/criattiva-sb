"""Entidade da tabela `audit_logs`."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class AuditLog(Entity):
    """Registro de quem alterou o quê no painel."""

    __table__ = "audit_logs"

    id: int | None = None
    admin_id: UUID | None = None
    actor_email: str | None = None
    action: str | None = None
    entity: str | None = None
    entity_id: str | None = None
    details: Any | None = None
    result: str | None = None
    created_at: datetime | None = None
