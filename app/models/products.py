"""Entidade da tabela `products`."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class Product(Entity):
    """Produto da loja."""

    __table__ = "products"

    id: UUID | None = None
    title: str | None = None
    slug: str | None = None
    description: str | None = None
    category_id: UUID | None = None
    price: Decimal | None = None
    compare_at_price: Decimal | None = None
    stock: int | None = None
    made_to_order: bool | None = None
    custom_options: Any | None = None
    images: Any | None = None
    featured: bool | None = None
    active: bool | None = None
    deleted_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
