import uuid

from fastapi import APIRouter, Body, Depends, File, HTTPException, Request, UploadFile
from psycopg import sql
from psycopg.types.json import Jsonb

from ...core.config import UPLOAD_DIR
from ...core.constants import IMAGE_TYPES, image_matches_type
from ...core.dependencies import auth_required, write_auth
from ...db import pool
from ...security import require_capability
from ...services.admin_auth import return_admin
from ...services.audit import audit
from ...services.business_rules import validate_banner_payload, validate_content_image, validate_customer_record, validate_order_update, validate_product_payload
from ...services.resources import as_uuid, clean_payload, resource_or_404

router = APIRouter()


@router.get("/api/admin/{resource}/trash")
def trash(resource: str, auth: dict = Depends(auth_required)):
    config = resource_or_404(resource)
    admin = return_admin(auth)
    require_capability(admin, config["capability"])
    if resource == "policies":
        raise HTTPException(status_code=404, detail="Seção não encontrada.")
    with pool.connection() as connection:
        query = sql.SQL("SELECT * FROM {} WHERE deleted_at IS NOT NULL ORDER BY deleted_at DESC LIMIT 200").format(sql.Identifier(config["table"]))
        return connection.execute(query).fetchall()


@router.post("/api/admin/media", status_code=201)
async def upload_media(request: Request, image: UploadFile = File(...), auth: dict = Depends(write_auth)):
    admin = return_admin(auth)
    if admin["role"] not in {"principal", "conteudo", "vendas"}:
        raise HTTPException(status_code=403, detail="Você não tem permissão para enviar imagens.")
    extension = IMAGE_TYPES.get(image.content_type or "")
    if not extension:
        raise HTTPException(status_code=400, detail="Envie uma imagem JPG, PNG, WebP ou GIF.")
    content = await image.read(8 * 1024 * 1024 + 1)
    if len(content) > 8 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="A imagem deve ter até 8 MB.")
    if not image_matches_type(content, image.content_type or ""):
        raise HTTPException(status_code=400, detail="O arquivo enviado não é uma imagem válida do tipo informado.")
    filename = f"{uuid.uuid4()}{extension}"
    (UPLOAD_DIR / filename).write_bytes(content)
    audit(admin, "upload", "media", filename, {"size": len(content), "mimetype": image.content_type})
    return {"url": f"/uploads/{filename}"}


@router.get("/api/admin/{resource}")
def list_resource(resource: str, auth: dict = Depends(auth_required)):
    config = resource_or_404(resource)
    admin = return_admin(auth)
    require_capability(admin, config["capability"])
    where = sql.SQL("") if resource == "policies" else sql.SQL(" WHERE deleted_at IS NULL")
    if resource in {"categories", "banners"}:
        ordering = sql.SQL("sort_order ASC,created_at DESC")
    elif resource == "policies":
        ordering = sql.SQL("updated_at DESC")
    else:
        ordering = sql.SQL("created_at DESC")
    query = sql.SQL("SELECT * FROM {}{} ORDER BY {} LIMIT 500").format(sql.Identifier(config["table"]), where, ordering)
    with pool.connection() as connection:
        return connection.execute(query).fetchall()


@router.post("/api/admin/{resource}", status_code=201)
def create_resource(resource: str, body: dict = Body(...), auth: dict = Depends(write_auth)):
    config = resource_or_404(resource)
    admin = return_admin(auth)
    require_capability(admin, config["capability"])
    data = clean_payload(body, config, creating=True)
    if config.get("order"):
        raise HTTPException(status_code=405, detail="Pedidos são recebidos pela loja virtual.")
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
        raise HTTPException(status_code=400, detail="Preencha os campos do registro.")
    fields = list(data)
    query = sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING *").format(
        sql.Identifier(config["table"]),
        sql.SQL(",").join(sql.Identifier(field) for field in fields),
        sql.SQL(",").join(sql.Placeholder() for _ in fields),
    )
    with pool.connection() as connection:
        row = connection.execute(query, tuple(data[field] for field in fields)).fetchone()
    audit(admin, "create", resource, row.get("id"), {"fields": fields})
    return row


@router.put("/api/admin/{resource}/{record_id}")
def update_resource(resource: str, record_id: str, body: dict = Body(...), auth: dict = Depends(write_auth)):
    config = resource_or_404(resource)
    admin = return_admin(auth)
    require_capability(admin, config["capability"])
    data = clean_payload(body, config)
    if not data:
        raise HTTPException(status_code=400, detail="Nenhum campo para atualizar.")
    record_uuid = as_uuid(record_id)
    fields = list(data)
    assignments = [sql.SQL("{}=%s").format(sql.Identifier(field)) for field in fields]
    assignments.append(sql.SQL("updated_at=now()"))
    active_clause = sql.SQL("") if resource == "policies" else sql.SQL(" AND deleted_at IS NULL")
    query = sql.SQL("UPDATE {} SET {} WHERE id=%s{} RETURNING *").format(
        sql.Identifier(config["table"]), sql.SQL(",").join(assignments), active_clause
    )
    with pool.connection() as connection:
        with connection.transaction():
            previous = None
            if resource == "policies":
                previous = connection.execute("SELECT * FROM policies WHERE id=%s FOR UPDATE", (record_uuid,)).fetchone()
                if not previous:
                    raise HTTPException(status_code=404, detail="Registro não encontrado.")
                connection.execute(
                    "INSERT INTO policy_versions(policy_id,title,content,changed_by) VALUES(%s,%s,%s,%s)",
                    (previous["id"], previous["title"], previous["content"], admin["email"]),
                )
            elif resource == "products":
                previous = connection.execute("SELECT price,compare_at_price,images,custom_options FROM products WHERE id=%s AND deleted_at IS NULL FOR UPDATE", (record_uuid,)).fetchone()
                if not previous:
                    raise HTTPException(status_code=404, detail="Produto não encontrado.")
                validate_product_payload(data, previous)
            elif resource == "banners":
                previous = connection.execute("SELECT starts_at,ends_at FROM banners WHERE id=%s AND deleted_at IS NULL FOR UPDATE", (record_uuid,)).fetchone()
                if not previous:
                    raise HTTPException(status_code=404, detail="Banner não encontrado.")
                validate_banner_payload(data, previous)
            elif resource in {"news", "pages"}:
                validate_content_image(data)
            elif resource == "customers":
                validate_customer_record(data)
            elif resource == "orders":
                previous = connection.execute("SELECT status,payment_status,payment_method,items FROM orders WHERE id=%s AND deleted_at IS NULL FOR UPDATE", (record_uuid,)).fetchone()
                if not previous:
                    raise HTTPException(status_code=404, detail="Pedido não encontrado.")
                validate_order_update(previous, data)
            elif resource == "quote_requests":
                previous = connection.execute("SELECT status FROM quote_requests WHERE id=%s AND deleted_at IS NULL FOR UPDATE", (record_uuid,)).fetchone()
                if not previous:
                    raise HTTPException(status_code=404, detail="Solicitação não encontrada.")
            row = connection.execute(query, tuple(data[field] for field in fields) + (record_uuid,)).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Registro não encontrado.")
            if resource == "orders" and previous["status"] != row["status"]:
                connection.execute(
                    "INSERT INTO order_events(order_id,admin_id,actor_email,old_status,new_status,note) VALUES(%s,%s,%s,%s,%s,%s)",
                    (record_uuid, admin["id"], admin["email"], previous["status"], row["status"], data.get("notes", "")),
                )
                if row["status"] == "cancelado":
                    for item in previous["items"] or []:
                        if item.get("product_id") and int(item.get("quantity", 0)) > 0:
                            if item.get("made_to_order") is False:
                                connection.execute("UPDATE products SET stock=stock+%s,updated_at=now() WHERE id=%s", (int(item["quantity"]), as_uuid(item["product_id"])))
                            elif "made_to_order" not in item:
                                connection.execute("UPDATE products SET stock=stock+%s,updated_at=now() WHERE id=%s AND made_to_order=false", (int(item["quantity"]), as_uuid(item["product_id"])))
            connection.execute(
                "INSERT INTO audit_logs(admin_id,actor_email,action,entity,entity_id,details,result) VALUES(%s,%s,'update',%s,%s,%s,'success')",
                (admin["id"], admin["email"], resource, str(record_id), Jsonb({"fields": fields, "oldStatus": previous.get("status") if previous else None, "newStatus": row.get("status")})),
            )
    return row


@router.delete("/api/admin/{resource}/{record_id}")
def delete_resource(resource: str, record_id: str, auth: dict = Depends(write_auth)):
    config = resource_or_404(resource)
    admin = return_admin(auth)
    require_capability(admin, config["capability"])
    if config.get("noDelete") or config.get("order"):
        raise HTTPException(status_code=405, detail="Este tipo de registro não pode ser excluído.")
    record_uuid = as_uuid(record_id)
    page_clause = sql.SQL(" AND system_page=false") if resource == "pages" else sql.SQL("")
    query = sql.SQL("UPDATE {} SET deleted_at=now() WHERE id=%s AND deleted_at IS NULL{} RETURNING id").format(sql.Identifier(config["table"]), page_clause)
    with pool.connection() as connection:
        row = connection.execute(query, (record_uuid,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Registro não encontrado ou protegido.")
    audit(admin, "soft_delete", resource, record_uuid)
    return {"message": "Registro movido para a lixeira."}


@router.patch("/api/admin/{resource}/{record_id}/restore")
def restore_resource(resource: str, record_id: str, auth: dict = Depends(write_auth)):
    config = resource_or_404(resource)
    admin = return_admin(auth)
    require_capability(admin, config["capability"])
    if resource == "policies":
        raise HTTPException(status_code=404, detail="Seção não encontrada.")
    record_uuid = as_uuid(record_id)
    query = sql.SQL("UPDATE {} SET deleted_at=NULL WHERE id=%s AND deleted_at IS NOT NULL RETURNING *").format(sql.Identifier(config["table"]))
    with pool.connection() as connection:
        if resource == "news":
            with connection.transaction():
                deleted = connection.execute("SELECT slug FROM news WHERE id=%s AND deleted_at IS NOT NULL FOR UPDATE", (record_uuid,)).fetchone()
                if not deleted:
                    raise HTTPException(status_code=404, detail="Registro não encontrado na lixeira.")
                conflict = connection.execute("SELECT 1 FROM news WHERE slug=%s AND deleted_at IS NULL", (deleted["slug"],)).fetchone()
                if conflict:
                    raise HTTPException(status_code=409, detail="Já existe uma novidade ativa com este slug. Altere o slug da novidade na lixeira antes de restaurar.")
                row = connection.execute(query, (record_uuid,)).fetchone()
        else:
            row = connection.execute(query, (record_uuid,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Registro não encontrado na lixeira.")
    audit(admin, "restore", resource, record_uuid)
    return row


@router.get("/api/admin/orders/{order_id}/history")
def order_history(order_id: str, auth: dict = Depends(auth_required)):
    admin = return_admin(auth)
    require_capability(admin, "orders")
    order_uuid = as_uuid(order_id)
    with pool.connection() as connection:
        return connection.execute("SELECT actor_email,old_status,new_status,note,created_at FROM order_events WHERE order_id=%s ORDER BY created_at DESC", (order_uuid,)).fetchall()
