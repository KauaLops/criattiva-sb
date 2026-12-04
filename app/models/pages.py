"""Entidade da tabela `pages`."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class Page(Entity):
    """Página institucional, como Sobre ou Contato."""

    __table__ = "pages"

    id: UUID | None = None
    title: str | None = None
    slug: str | None = None
    content: str | None = None
    image_url: str | None = None
    status: str | None = None
    system_page: bool | None = None
    deleted_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
