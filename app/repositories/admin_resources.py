import uuid

from psycopg import sql

from ..core.constants import RESOURCE_LISTING
from ..schemas.admin_resources import ListQuery

LEGACY_LIST_LIMIT = 500
TRASH_LIMIT = 200


def escape_like(term: str) -> str:
    """Faz % e _ digitados na busca valerem como texto, e não como curingas do LIKE."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class AdminResourceRepository:
    """SQL genérico das seções do painel (produtos, pedidos, páginas...).

    O nome da tabela vem sempre de RESOURCES (lista fechada) e é montado com sql.Identifier.
    """

    def __init__(self, connection, resource: str, config: dict):
        self.connection = connection
        self.resource = resource
        self.table = sql.Identifier(config["table"])
        self.soft_delete = resource != "policies"

    def _ordering(self) -> sql.Composable:
        if self.resource in {"categories", "banners"}:
            return sql.SQL("sort_order ASC,created_at DESC,id")
        if self.resource == "policies":
            return sql.SQL("updated_at DESC,id")
        return sql.SQL("created_at DESC,id")

    def _active_clause(self) -> sql.Composable:
        return sql.SQL("deleted_at IS NULL") if self.soft_delete else sql.SQL("true")

    def list_recent(self) -> list[dict]:
        query = sql.SQL("SELECT * FROM {} WHERE {} ORDER BY {} LIMIT {}").format(
            self.table, self._active_clause(), self._ordering(), sql.Literal(LEGACY_LIST_LIMIT)
        )
        return self.connection.execute(query).fetchall()

    def paginate(self, list_query: ListQuery) -> tuple[list[dict], int]:
        conditions = [self._active_clause()]
        params: list = []
        search_fields = RESOURCE_LISTING.get(self.resource, {}).get("search", [])
        if list_query.search and search_fields:
            text = sql.SQL(",").join(sql.SQL("{}::text").format(sql.Identifier(name)) for name in search_fields)
            conditions.append(sql.SQL("concat_ws(' ',{}) ILIKE %s ESCAPE '\\'").format(text))
            params.append(f"%{escape_like(list_query.search)}%")
        for name, value in list_query.filters.items():
            conditions.append(sql.SQL("{}=%s").format(sql.Identifier(name)))
            params.append(value)
        where = sql.SQL(" AND ").join(conditions)
        total = self.connection.execute(sql.SQL("SELECT count(*)::int AS total FROM {} WHERE {}").format(self.table, where), params).fetchone()["total"]
        rows = self.connection.execute(
            sql.SQL("SELECT * FROM {} WHERE {} ORDER BY {} LIMIT %s OFFSET %s").format(self.table, where, self._ordering()),
            [*params, list_query.per_page, list_query.offset],
        ).fetchall()
        return rows, total

    def trash(self) -> list[dict]:
        query = sql.SQL("SELECT * FROM {} WHERE deleted_at IS NOT NULL ORDER BY deleted_at DESC LIMIT {}").format(self.table, sql.Literal(TRASH_LIMIT))
        return self.connection.execute(query).fetchall()

    def insert(self, data: dict) -> dict:
        fields = list(data)
        query = sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING *").format(
            self.table,
            sql.SQL(",").join(sql.Identifier(name) for name in fields),
            sql.SQL(",").join(sql.Placeholder() for _ in fields),
        )
        return self.connection.execute(query, tuple(data[name] for name in fields)).fetchone()

    def lock(self, record_id: uuid.UUID) -> dict | None:
        """Lê e bloqueia o registro ativo até o fim da transação (evita duas edições simultâneas)."""
        query = sql.SQL("SELECT * FROM {} WHERE id=%s AND {} FOR UPDATE").format(self.table, self._active_clause())
        return self.connection.execute(query, (record_id,)).fetchone()

    def update(self, record_id: uuid.UUID, data: dict) -> dict | None:
        fields = list(data)
        assignments = [sql.SQL("{}=%s").format(sql.Identifier(name)) for name in fields]
        assignments.append(sql.SQL("updated_at=now()"))
        query = sql.SQL("UPDATE {} SET {} WHERE id=%s AND {} RETURNING *").format(self.table, sql.SQL(",").join(assignments), self._active_clause())
        return self.connection.execute(query, (*(data[name] for name in fields), record_id)).fetchone()

    def move_to_trash(self, record_id: uuid.UUID) -> dict | None:
        protected = sql.SQL(" AND system_page=false") if self.resource == "pages" else sql.SQL("")
        query = sql.SQL("UPDATE {} SET deleted_at=now() WHERE id=%s AND deleted_at IS NULL{} RETURNING id").format(self.table, protected)
        return self.connection.execute(query, (record_id,)).fetchone()

    def lock_deleted(self, record_id: uuid.UUID) -> dict | None:
        query = sql.SQL("SELECT * FROM {} WHERE id=%s AND deleted_at IS NOT NULL FOR UPDATE").format(self.table)
        return self.connection.execute(query, (record_id,)).fetchone()

    def active_slug_exists(self, slug: str) -> bool:
        query = sql.SQL("SELECT 1 FROM {} WHERE slug=%s AND deleted_at IS NULL").format(self.table)
        return self.connection.execute(query, (slug,)).fetchone() is not None

    def restore(self, record_id: uuid.UUID) -> dict | None:
        query = sql.SQL("UPDATE {} SET deleted_at=NULL WHERE id=%s AND deleted_at IS NOT NULL RETURNING *").format(self.table)
        return self.connection.execute(query, (record_id,)).fetchone()

    def save_policy_version(self, policy: dict, changed_by: str) -> None:
        self.connection.execute(
            "INSERT INTO policy_versions(policy_id,title,content,changed_by) VALUES(%s,%s,%s,%s)",
            (policy["id"], policy["title"], policy["content"], changed_by),
        )
