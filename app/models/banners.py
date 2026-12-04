"""Entidade da tabela `banners`."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class Banner(Entity):
    """Banner ou campanha exibida na loja."""

    __table__ = "banners"

    id: UUID | None = None
    title: str | None = None
    description: str | None = None
    image_url: str | None = None
    button_text: str | None = None
    button_url: str | None = None
    placement: str | None = None
    active: bool | None = None
    sort_order: int | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    deleted_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
