from typing import Any

from psycopg.types.json import Jsonb


class AuditRepository:
    """Grava a trilha de auditoria (tabela audit_logs) na conexão recebida.

    Usar a mesma conexão da operação faz o registro entrar na mesma transação.
    """

    def __init__(self, connection):
        self.connection = connection

    def record(self, admin: dict | None, action: str, entity: str, entity_id: Any = None, details: dict | None = None, result: str = "success") -> None:
        self.connection.execute(
            "INSERT INTO audit_logs(admin_id,actor_email,action,entity,entity_id,details,result) VALUES(%s,%s,%s,%s,%s,%s,%s)",
            (admin.get("id") if admin else None, admin.get("email") if admin else "sistema", action, entity, str(entity_id) if entity_id else None, Jsonb(details or {}), result),
        )
