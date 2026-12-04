"""Base das entidades. Cada entidade é uma dataclass com os campos da tabela; todos aceitam None porque
as consultas costumam buscar só parte das colunas."""
from dataclasses import asdict, fields
from typing import Any, ClassVar, Self


class Entity:
    __table__: ClassVar[str]

    @classmethod
    def columns(cls) -> tuple[str, ...]:
        return tuple(item.name for item in fields(cls))

    @classmethod
    def from_row(cls, row: dict[str, Any] | None) -> Self | None:
        """Monta a entidade a partir de uma linha do banco. Colunas calculadas que não são da tabela ficam de fora."""
        if row is None:
            return None
        names = set(cls.columns())
        return cls(**{key: value for key, value in row.items() if key in names})

    def to_dict(self, *, skip_none: bool = False) -> dict[str, Any]:
        data = asdict(self)
        return {key: value for key, value in data.items() if value is not None} if skip_none else data
