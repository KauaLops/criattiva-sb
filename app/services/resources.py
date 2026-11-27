import json
import uuid
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from fastapi import HTTPException
from psycopg import sql
from psycopg.errors import ForeignKeyViolation, UniqueViolation
from psycopg.types.json import Jsonb

from ..core.constants import RESOURCES

def safe_error(error: Exception) -> str:
    if isinstance(error, UniqueViolation):
        return "Já existe um registro com este identificador."
    if isinstance(error, ForeignKeyViolation):
        return "O registro vinculado não existe."
    if getattr(error, "sqlstate", None) in {"23514", "22P02"}:
        return "Confira os campos e valores informados."
    return str(error) or "Não foi possível concluir a operação."

def resource_or_404(resource: str) -> dict:
    config = RESOURCES.get(resource)
    if not config:
        raise HTTPException(status_code=404, detail="Seção não encontrada.")
    return config

def as_uuid(value: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError) as error:
        raise HTTPException(status_code=400, detail="Identificador inválido.") from error

def clean_payload(body: dict, config: dict, creating: bool = False) -> dict:
    if creating and config.get("noCreate"):
        raise HTTPException(status_code=405, detail="Este registro não pode ser criado por aqui.")
    data = {field: body[field] for field in config["fields"] if field in body}
    for field in config.get("numeric", []):
        if field not in data:
            continue
        value = data[field]
        if value in ("", None):
            data[field] = config.get("defaults", {}).get(field) if field in config.get("defaults", {}) else None
            continue
        try:
            number = Decimal(str(value))
            if not number.is_finite():
                raise InvalidOperation
            if field in config.get("integer", []) and number != number.to_integral_value():
                raise InvalidOperation
            data[field] = int(number) if field in config.get("integer", []) else number
        except (InvalidOperation, ValueError, TypeError):
            raise HTTPException(status_code=400, detail=f"Valor inválido no campo {field}.")
    for field in config.get("nullable", []):
        if data.get(field) == "":
            data[field] = None
    if "category_id" in data and data["category_id"]:
        data["category_id"] = as_uuid(data["category_id"])
    for field in ("publish_at", "starts_at", "ends_at"):
        if isinstance(data.get(field), str) and data[field]:
            try:
                data[field] = datetime.fromisoformat(data[field].replace("Z", "+00:00"))
            except ValueError as error:
                raise HTTPException(status_code=400, detail=f"Data inválida no campo {field}.") from error
    for field in config.get("boolean", []):
        if field in data:
            data[field] = data[field] is True or data[field] in ("true", "1", 1)
    for field in config.get("json", []):
        if field in data and isinstance(data[field], str):
            try:
                data[field] = json.loads(data[field])
            except json.JSONDecodeError as error:
                raise HTTPException(status_code=400, detail=f"O campo {field} deve conter JSON válido.") from error
        if field in data:
            data[field] = Jsonb(data[field])
    if config["table"] == "news" and data.get("status") == "scheduled" and not data.get("publish_at"):
        raise HTTPException(status_code=400, detail="Informe a data e a hora para agendar a novidade.")
    return data
