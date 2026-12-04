from fastapi import APIRouter, Body, Depends, HTTPException
from psycopg.types.json import Jsonb

from ...core.constants import EMAIL_RE, SETTINGS_KEYS
from ...core.dependencies import auth_required, write_auth
from ...db import pool
from ...security import hash_password, require_capability
from ...repositories.settings import SettingsRepository
from ...services.about_page import SECTION_NAMES, automatic_metrics, normalize_about, stored_about
from ...services.admin_auth import return_admin
from ...services.audit import audit
from ...services.business_rules import normalize_setting_methods, validate_setting
from ...services.resources import as_uuid

router = APIRouter(tags=["Painel: gestão"])


@router.get("/admin/dashboard", summary="Indicadores do dashboard")
def dashboard(auth: dict = Depends(auth_required)):
    admin = return_admin(auth)
    require_capability(admin, "dashboard")
    with pool.connection() as connection:
        orders = connection.execute("""SELECT COUNT(*) FILTER (WHERE status NOT IN ('cancelado','aguardando_pagamento'))::int AS count,
          COALESCE(SUM(total) FILTER (WHERE payment_status='pago' AND status<>'cancelado'),0)::numeric(12,2) AS revenue,
          COUNT(*) FILTER (WHERE status='recebido')::int AS pending,
          COUNT(*) FILTER (WHERE status='aguardando_pagamento')::int AS awaiting_payment FROM orders WHERE deleted_at IS NULL""").fetchone()
        products = connection.execute("""SELECT COUNT(*) FILTER (WHERE active=true)::int AS count,
          COUNT(*) FILTER (WHERE active=true AND stock=0 AND made_to_order=false)::int AS unavailable,
          COUNT(*) FILTER (WHERE compare_at_price>price AND active=true)::int AS sale FROM products WHERE deleted_at IS NULL""").fetchone()
        customers = connection.execute("SELECT COUNT(*)::int AS count FROM customers WHERE deleted_at IS NULL").fetchone()
        news = connection.execute("""SELECT COUNT(*) FILTER (WHERE (status='published' AND (publish_at IS NULL OR publish_at<=now()))
          OR (status='scheduled' AND publish_at<=now()))::int AS published FROM news WHERE deleted_at IS NULL""").fetchone()
        quotes = connection.execute("SELECT COUNT(*)::int AS count FROM quote_requests WHERE status='nova' AND deleted_at IS NULL").fetchone()
        activity = connection.execute("SELECT id,actor_email,action,entity,entity_id,created_at FROM audit_logs ORDER BY created_at DESC LIMIT 8").fetchall()
        chart = connection.execute("""SELECT date_trunc('day',created_at)::date AS day,
          COALESCE(SUM(total) FILTER (WHERE payment_status='pago' AND status<>'cancelado'),0)::numeric(12,2) AS revenue,
          COUNT(*)::int AS orders FROM orders WHERE created_at>=now()-interval '6 days' AND deleted_at IS NULL
          GROUP BY 1 ORDER BY 1""").fetchall()
    return {"metrics": {"orders": orders["count"], "revenue": orders["revenue"], "pendingOrders": orders["pending"],
            "products": products["count"], "unavailable": products["unavailable"], "saleProducts": products["sale"],
            "customers": customers["count"], "news": news["published"], "quoteRequests": quotes["count"]},
            "awaitingPayments": orders["awaiting_payment"], "activity": activity, "chart": chart}


@router.get("/admin/audit", summary="Registro de auditoria")
def get_audit(auth: dict = Depends(auth_required)):
    admin = return_admin(auth)
    require_capability(admin, "audit")
    with pool.connection() as connection:
        return connection.execute("SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT 200").fetchall()


@router.get("/admin/admins", summary="Listar equipe administrativa")
def list_admins(auth: dict = Depends(auth_required)):
    admin = return_admin(auth)
    require_capability(admin, "admins")
    with pool.connection() as connection:
        return connection.execute("SELECT id,name,email,role,active,created_at FROM admins ORDER BY created_at DESC").fetchall()


@router.post("/admin/admins", status_code=201, summary="Criar acesso administrativo")
def create_admin(body: dict = Body(...), auth: dict = Depends(write_auth)):
    admin = return_admin(auth)
    require_capability(admin, "admins")
    name = str(body.get("name") or "").strip()
    email = str(body.get("email") or "").strip().lower()
    password = str(body.get("password") or "")
    role = str(body.get("role") or "")
    if not name or not EMAIL_RE.fullmatch(email) or role not in {"conteudo", "vendas"}:
        raise HTTPException(status_code=400, detail="Confira nome, e-mail e perfil.")
    try:
        password_hash = hash_password(password)
    except ValueError:
        raise HTTPException(status_code=400, detail="A senha deve ter de 12 a 72 bytes.")
    with pool.connection() as connection:
        row = connection.execute("INSERT INTO admins(name,email,password_hash,role) VALUES(%s,%s,%s,%s) RETURNING id,name,email,role,active,created_at", (name, email, password_hash, role)).fetchone()
    audit(admin, "create", "admin", row["id"], {"email": email, "role": role})
    return row


@router.patch("/admin/admins/{admin_id}", summary="Alterar acesso administrativo")
def patch_admin(admin_id: str, body: dict = Body(...), auth: dict = Depends(write_auth)):
    admin = return_admin(auth)
    require_capability(admin, "admins")
    target_id = as_uuid(admin_id)
    if target_id == admin["id"]:
        raise HTTPException(status_code=400, detail="Não é possível alterar o próprio acesso por aqui.")
    active = body.get("active") if "active" in body else None
    if active is not None:
        active = active is True or active == "true"
    role = body.get("role")
    if role and role not in {"conteudo", "vendas"}:
        raise HTTPException(status_code=400, detail="Perfil inválido.")
    with pool.connection() as connection:
        row = connection.execute("""UPDATE admins SET active=COALESCE(%s,active),role=COALESCE(%s,role),updated_at=now()
          WHERE id=%s AND role<>'principal' RETURNING id,name,email,role,active""", (active, role, target_id)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Administrador não encontrado.")
        if active is False:
            connection.execute("DELETE FROM admin_sessions WHERE admin_id=%s", (target_id,))
    audit(admin, "update", "admin", target_id, {"active": active, "role": role})
    return row


@router.post("/admin/admins/{admin_id}/sessions/revoke", summary="Encerrar sessões de um administrador")
def revoke_admin_sessions(admin_id: str, auth: dict = Depends(write_auth)):
    admin = return_admin(auth)
    require_capability(admin, "admins")
    target_id = as_uuid(admin_id)
    with pool.connection() as connection:
        target = connection.execute("SELECT id,email FROM admins WHERE id=%s AND role<>'principal'", (target_id,)).fetchone()
        if not target:
            raise HTTPException(status_code=404, detail="Administrador não encontrado.")
        connection.execute("DELETE FROM admin_sessions WHERE admin_id=%s", (target_id,))
    audit(admin, "revoke_sessions", "admin", target_id, {"email": target["email"]})
    return {"message": "Sessões administrativas encerradas."}


@router.get("/admin/settings", summary="Ler configurações da loja")
def get_settings(auth: dict = Depends(auth_required)):
    admin = return_admin(auth)
    require_capability(admin, "settings")
    with pool.connection() as connection:
        return connection.execute("SELECT setting_key AS key,value,updated_at FROM store_settings ORDER BY setting_key").fetchall()


@router.put("/admin/settings/{key}", summary="Salvar uma configuração da loja")
def put_setting(key: str, body: dict = Body(...), auth: dict = Depends(write_auth)):
    admin = return_admin(auth)
    require_capability(admin, "settings")
    value = body.get("value")
    if key not in SETTINGS_KEYS or not isinstance(value, dict):
        raise HTTPException(status_code=400, detail="Configuração inválida.")
    value = normalize_setting_methods(key, value)
    validate_setting(key, value)
    with pool.connection() as connection:
        row = connection.execute("""INSERT INTO store_settings(setting_key,value) VALUES(%s,%s)
          ON CONFLICT(setting_key) DO UPDATE SET value=EXCLUDED.value,updated_at=now()
          RETURNING setting_key AS key,value,updated_at""", (key, Jsonb(value))).fetchone()
    audit(admin, "update", "setting", key, {"keys": list(value)})
    return row


@router.get("/admin/about", summary="Ler o conteúdo da página Sobre Nós")
def get_about(auth: dict = Depends(auth_required)):
    admin = return_admin(auth)
    require_capability(admin, "about")
    with pool.connection() as connection:
        content = stored_about(SettingsRepository(connection).get("about"))
        automatic = automatic_metrics(connection)
    return {"content": content, "automaticMetrics": automatic, "sectionNames": SECTION_NAMES}


@router.put("/admin/about", summary="Publicar o conteúdo da página Sobre Nós")
def put_about(body: dict = Body(...), auth: dict = Depends(write_auth)):
    admin = return_admin(auth)
    require_capability(admin, "about")
    content = normalize_about(body.get("value"))
    with pool.connection() as connection:
        connection.execute(
            """INSERT INTO store_settings(setting_key,value) VALUES('about',%s)
               ON CONFLICT(setting_key) DO UPDATE SET value=EXCLUDED.value,updated_at=now()""",
            (Jsonb(content),),
        )
    audit(admin, "update", "setting", "about", {"sections": [key for key in content["sectionOrder"] if content["sections"][key]["enabled"]]})
    return {"content": content, "message": "Página Sobre Nós publicada."}


@router.get("/admin/policies/{policy_id}/versions", summary="Versões anteriores de uma política")
def policy_versions(policy_id: str, auth: dict = Depends(auth_required)):
    admin = return_admin(auth)
    require_capability(admin, "policies")
    policy_uuid = as_uuid(policy_id)
    with pool.connection() as connection:
        return connection.execute("SELECT id,title,content,changed_by,created_at FROM policy_versions WHERE policy_id=%s ORDER BY created_at DESC LIMIT 100", (policy_uuid,)).fetchall()


@router.get("/admin/orders/{order_id}/details", summary="Detalhes de um pedido")
def order_details(order_id: str, auth: dict = Depends(auth_required)):
    admin = return_admin(auth)
    require_capability(admin, "orders")
    order_uuid = as_uuid(order_id)
    with pool.connection() as connection:
        order = connection.execute("SELECT * FROM orders WHERE id=%s AND deleted_at IS NULL", (order_uuid,)).fetchone()
        events = connection.execute("SELECT actor_email,old_status,new_status,note,created_at FROM order_events WHERE order_id=%s ORDER BY created_at DESC", (order_uuid,)).fetchall()
    if not order:
        raise HTTPException(status_code=404, detail="Pedido não encontrado.")
    return {"order": order, "events": events}


@router.get("/admin/customers/{customer_id}/orders", summary="Pedidos de um cliente")
def customer_orders(customer_id: str, auth: dict = Depends(auth_required)):
    admin = return_admin(auth)
    require_capability(admin, "customers")
    customer_uuid = as_uuid(customer_id)
    with pool.connection() as connection:
        return connection.execute("SELECT id,order_number,status,payment_status,total,created_at FROM orders WHERE customer_id=%s AND deleted_at IS NULL ORDER BY created_at DESC", (customer_uuid,)).fetchall()
