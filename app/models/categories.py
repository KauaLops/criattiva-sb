"""Entidade da tabela `categories`."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class Category(Entity):
    """Categoria de produtos."""

    __table__ = "categories"

    id: UUID | None = None
    name: str | None = None
    slug: str | None = None
    description: str | None = None
    sort_order: int | None = None
    active: bool | None = None
    deleted_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
