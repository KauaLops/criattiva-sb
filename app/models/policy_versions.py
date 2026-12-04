"""Entidade da tabela `policy_versions`."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class PolicyVersion(Entity):
    """Versão anterior de um termo ou política."""

    __table__ = "policy_versions"

    id: int | None = None
    policy_id: UUID | None = None
    title: str | None = None
    content: str | None = None
    changed_by: str | None = None
    created_at: datetime | None = None
