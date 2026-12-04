"""Entidade da tabela `review_helpful_votes`."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .base import Entity


@dataclass(slots=True)
class ReviewHelpfulVote(Entity):
    """Voto de "Útil" em uma avaliação de produto (um por pessoa)."""

    __table__ = "review_helpful_votes"

    review_id: UUID | None = None
    voter_hash: str | None = None
    created_at: datetime | None = None
