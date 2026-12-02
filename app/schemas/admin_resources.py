import math
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from ..core.constants import RESOURCE_LISTING
from ..core.errors import DomainError

DEFAULT_PER_PAGE = 20
MAX_PER_PAGE = 100
MAX_SEARCH_LENGTH = 100
TRUE_VALUES = {"true", "1", "sim"}
FALSE_VALUES = {"false", "0", "nao", "não"}


def _positive_int(value: str | None, default: int, label: str) -> int:
    if value in (None, ""):
        return default
    try:
        number = int(str(value))
    except ValueError as error:
        raise DomainError(f"O parâmetro {label} deve ser um número inteiro.") from error
    if number < 1:
        raise DomainError(f"O parâmetro {label} deve ser maior que zero.")
    return number


def _filter_value(name: str, rule: Any, raw: str) -> Any:
    value = raw.strip()
    if rule == "boolean":
        lowered = value.lower()
        if lowered in TRUE_VALUES:
            return True
        if lowered in FALSE_VALUES:
            return False
        raise DomainError(f"Use true ou false no filtro {name}.")
    if rule == "uuid":
        try:
            return uuid.UUID(value)
        except ValueError as error:
            raise DomainError(f"Identificador inválido no filtro {name}.") from error
    if value not in rule:
        raise DomainError(f"Valor inválido no filtro {name}.")
    return value


@dataclass(frozen=True)
class ListQuery:
    """Parâmetros validados da listagem paginada do painel (página, busca e filtros)."""

    page: int = 1
    per_page: int = DEFAULT_PER_PAGE
    search: str = ""
    filters: dict[str, Any] = field(default_factory=dict)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.per_page

    @classmethod
    def from_params(cls, resource: str, params: Mapping[str, str]) -> "ListQuery":
        listing = RESOURCE_LISTING.get(resource, {"search": [], "filters": {}})
        page = _positive_int(params.get("page"), 1, "page")
        per_page = min(_positive_int(params.get("per_page"), DEFAULT_PER_PAGE, "per_page"), MAX_PER_PAGE)
        search = (params.get("q") or "").strip()
        if len(search) > MAX_SEARCH_LENGTH:
            raise DomainError(f"A busca pode ter até {MAX_SEARCH_LENGTH} caracteres.")
        filters = {}
        for name, rule in listing["filters"].items():
            raw = params.get(name)
            if raw not in (None, ""):
                filters[name] = _filter_value(name, rule, raw)
        return cls(page=page, per_page=per_page, search=search, filters=filters)


@dataclass(frozen=True)
class PageResult:
    items: list[dict]
    total: int
    query: ListQuery

    def to_response(self) -> dict:
        pages = max(1, math.ceil(self.total / self.query.per_page))
        return {"items": self.items, "total": self.total, "page": self.query.page, "per_page": self.query.per_page, "pages": pages}
