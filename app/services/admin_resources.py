import uuid
from collections.abc import Mapping

from ..core.errors import DomainError
from ..repositories.admin_resources import AdminResourceRepository
from ..repositories.audit import AuditRepository
from ..repositories.orders import OrderRepository
from ..schemas.admin_resources import ListQuery, PageResult
from .audit import audit
from .business_rules import validate_banner_payload, validate_content_image, validate_customer_record, validate_order_update, validate_product_payload
from .resources import as_uuid, clean_payload

# Seções cuja edição precisa ler (e bloquear) o registro atual antes de gravar.
LOCK_BEFORE_UPDATE = {
    "policies": "Registro não encontrado.",
    "products": "Produto não encontrado.",
    "banners": "Banner não encontrado.",
    "orders": "Pedido não encontrado.",
    "quote_requests": "Solicitação não encontrada.",
}


class AdminResourceService:
    """Regras do CRUD do painel: validação, versões de políticas, histórico de pedidos,
    devolução de estoque e auditoria. Permissões são conferidas antes, na rota."""

    def __init__(self, pool):
        self.pool = pool

    def list_records(self, resource: str, config: dict, params: Mapping[str, str]) -> list[dict] | dict:
        """Sem "page" devolve a lista simples (até 500 itens), como antes; com "page" devolve uma página."""
        with self.pool.connection() as connection:
            repository = AdminResourceRepository(connection, resource, config)
            if "page" not in params:
                return repository.list_recent()
            list_query = ListQuery.from_params(resource, params)
            rows, total = repository.paginate(list_query)
        return PageResult(rows, total, list_query).to_response()

    def trash(self, resource: str, config: dict) -> list[dict]:
        if resource == "policies":
            raise DomainError("Seção não encontrada.", 404)
        with self.pool.connection() as connection:
            return AdminResourceRepository(connection, resource, config).trash()

    def create(self, resource: str, config: dict, body: dict, admin: dict) -> dict:
        data = clean_payload(body, config, creating=True)
        if config.get("order"):
            raise DomainError("Pedidos são recebidos pela loja virtual.", 405)
        if resource == "products":
            validate_product_payload(data)
        elif resource == "customers":
            validate_customer_record(data, creating=True)
        elif resource == "banners":
            validate_banner_payload(data)
        elif resource in {"news", "pages"}:
            validate_content_image(data)
        if resource == "policies":
            data.setdefault("policy_key", str(uuid.uuid4()))
        if not data:
            raise DomainError("Preencha os campos do registro.")
        with self.pool.connection() as connection:
            row = AdminResourceRepository(connection, resource, config).insert(data)
        audit(admin, "create", resource, row.get("id"), {"fields": list(data)})
        return row

    def update(self, resource: str, config: dict, record_id: str, body: dict, admin: dict) -> dict:
        data = clean_payload(body, config)
        if not data:
            raise DomainError("Nenhum campo para atualizar.")
        record_uuid = as_uuid(record_id)
        with self.pool.connection() as connection, connection.transaction():
            repository = AdminResourceRepository(connection, resource, config)
            previous = self._lock_and_validate(repository, resource, record_uuid, data, admin)
            row = repository.update(record_uuid, data)
            if not row:
                raise DomainError("Registro não encontrado.", 404)
            if resource == "orders" and previous["status"] != row["status"]:
                orders = OrderRepository(connection)
                orders.insert_admin_event(record_uuid, admin, previous["status"], row["status"], data.get("notes", ""))
                if row["status"] == "cancelado":
                    orders.return_stock(previous["items"])
            details = {"fields": list(data), "oldStatus": previous.get("status") if previous else None, "newStatus": row.get("status")}
            AuditRepository(connection).record(admin, "update", resource, record_id, details)
        return row

    def _lock_and_validate(self, repository: AdminResourceRepository, resource: str, record_uuid: uuid.UUID, data: dict, admin: dict) -> dict | None:
        previous = None
        if resource in LOCK_BEFORE_UPDATE:
            previous = repository.lock(record_uuid)
            if not previous:
                raise DomainError(LOCK_BEFORE_UPDATE[resource], 404)
        if resource == "policies":
            repository.save_policy_version(previous, admin["email"])
        elif resource == "products":
            validate_product_payload(data, previous)
        elif resource == "banners":
            validate_banner_payload(data, previous)
        elif resource in {"news", "pages"}:
            validate_content_image(data)
        elif resource == "customers":
            validate_customer_record(data)
        elif resource == "orders":
            validate_order_update(previous, data)
        return previous

    def delete(self, resource: str, config: dict, record_id: str, admin: dict) -> dict:
        if config.get("noDelete") or config.get("order"):
            raise DomainError("Este tipo de registro não pode ser excluído.", 405)
        record_uuid = as_uuid(record_id)
        with self.pool.connection() as connection:
            row = AdminResourceRepository(connection, resource, config).move_to_trash(record_uuid)
        if not row:
            raise DomainError("Registro não encontrado ou protegido.", 404)
        audit(admin, "soft_delete", resource, record_uuid)
        return {"message": "Registro movido para a lixeira."}

    def restore(self, resource: str, config: dict, record_id: str, admin: dict) -> dict:
        if resource == "policies":
            raise DomainError("Seção não encontrada.", 404)
        record_uuid = as_uuid(record_id)
        with self.pool.connection() as connection, connection.transaction():
            repository = AdminResourceRepository(connection, resource, config)
            if resource == "news":
                deleted = repository.lock_deleted(record_uuid)
                if not deleted:
                    raise DomainError("Registro não encontrado na lixeira.", 404)
                if repository.active_slug_exists(deleted["slug"]):
                    raise DomainError("Já existe uma novidade ativa com este slug. Altere o slug da novidade na lixeira antes de restaurar.", 409)
            row = repository.restore(record_uuid)
        if not row:
            raise DomainError("Registro não encontrado na lixeira.", 404)
        audit(admin, "restore", resource, record_uuid)
        return row

    def order_history(self, order_id: str) -> list[dict]:
        order_uuid = as_uuid(order_id)
        with self.pool.connection() as connection:
            return OrderRepository(connection).history(order_uuid)
