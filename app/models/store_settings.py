"""Entidade da tabela `store_settings`."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from .base import Entity


@dataclass(slots=True)
class StoreSetting(Entity):
    """Configuração da loja guardada como JSON."""

    __table__ = "store_settings"

    setting_key: str | None = None
    value: Any | None = None
    updated_at: datetime | None = None
