"""Entidade da tabela `news`."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class News(Entity):
    """Novidade publicada na loja."""

    __table__ = "news"

    id: UUID | None = None
    title: str | None = None
    slug: str | None = None
    excerpt: str | None = None
    body: str | None = None
    category: str | None = None
    image_url: str | None = None
    video_url: str | None = None
    status: str | None = None
    publish_at: datetime | None = None
    featured: bool | None = None
    deleted_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
