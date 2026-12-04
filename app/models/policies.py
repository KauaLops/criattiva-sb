"""Entidade da tabela `policies`."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class Policy(Entity):
    """Termo ou política da loja."""

    __table__ = "policies"

    id: UUID | None = None
    policy_key: str | None = None
    title: str | None = None
    content: str | None = None
    updated_at: datetime | None = None
