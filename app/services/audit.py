from typing import Any

from ..db import pool
from ..repositories.audit import AuditRepository

def audit(admin: dict | None, action: str, entity: str, entity_id: Any = None, details: dict | None = None, result: str = "success") -> None:
    with pool.connection() as connection:
        AuditRepository(connection).record(admin, action, entity, entity_id, details, result)
