"""Entidade da tabela `reviews`."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class Review(Entity):
    """Avaliação de um cliente."""

    __table__ = "reviews"

    id: UUID | None = None
    product_id: UUID | None = None
    customer_name: str | None = None
    rating: int | None = None
    comment: str | None = None
    approved: bool | None = None
    featured: bool | None = None
    deleted_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    customer_account_id: UUID | None = None
    tags: list[str] | None = None
    photos: list[str] | None = None
    variant: dict | None = None
