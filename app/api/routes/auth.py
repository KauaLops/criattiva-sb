import os
import secrets
import smtplib
from email.message import EmailMessage

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response
from psycopg.types.json import Jsonb

from ...core.config import IS_PRODUCTION, LOG, SESSION_COOKIE
from ...core.dependencies import auth_required, write_auth
from ...db import pool
from ...security import hash_password, token_hash, verify_password
from ...services.admin_auth import return_admin, set_session_cookie
from ...services.audit import audit
from ...services.rate_limit import rate_check

router = APIRouter(tags=["Painel: acesso"])


@router.post("/admin/login", summary="Entrar no painel")
def admin_login(request: Request, response: Response, body: dict = Body(...)):
    rate_check(request, "login")
    email = str(body.get("email") or "").strip().lower()
    password = str(body.get("password") or "")
    if not email or not password:
        raise HTTPException(status_code=400, detail="Informe seu e-mail e sua senha.")
    with pool.connection() as connection:
        admin = connection.execute(
            "SELECT id,name,email,password_hash,role,active FROM admins WHERE lower(email)=lower(%s)", (email,)
        ).fetchone()
    if not admin or not admin["active"] or not verify_password(password, admin["password_hash"]):
        try:
            audit(None, "login_failed", "admin", email, {"ip": request.client.host if request.client else ""}, "denied")
        except Exception:
            LOG.exception("Falha ao registrar tentativa de acesso")
        raise HTTPException(status_code=401, detail="E-mail ou senha inválidos.")
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(24)
    with pool.connection() as connection:
        connection.execute(
            """INSERT INTO admin_sessions(admin_id,token_hash,csrf_token,expires_at,ip_address,user_agent)
               VALUES(%s,%s,%s,now()+interval '12 hours',%s,%s)""",
            (admin["id"], token_hash(token), csrf, request.client.host if request.client else None, request.headers.get("user-agent", "")[:500]),
        )
    set_session_cookie(response, token)
    audit({"id": admin["id"], "email": admin["email"]}, "login", "admin", admin["id"], {"ip": request.client.host if request.client else ""})
    return {"admin": {key: admin[key] for key in ("id", "name", "email", "role")}, "csrfToken": csrf}


@router.post("/admin/password/recovery", summary="Pedir link de redefinição de senha da equipe")
def password_recovery(request: Request, body: dict = Body(...)):
    rate_check(request, "recovery")
    email = str(body.get("email") or "").strip().lower()
    with pool.connection() as connection:
        admin = connection.execute("SELECT id,email,name FROM admins WHERE lower(email)=lower(%s) AND active=true", (email,)).fetchone()
        smtp_ready = all(os.getenv(key) for key in ("SMTP_HOST", "SMTP_USER", "SMTP_PASS"))
        if admin and smtp_ready:
            connection.execute("UPDATE admin_password_resets SET used_at=now() WHERE admin_id=%s AND used_at IS NULL", (admin["id"],))
            token = secrets.token_urlsafe(32)
            connection.execute(
                "INSERT INTO admin_password_resets(admin_id,token_hash,expires_at) VALUES(%s,%s,now()+interval '30 minutes')",
                (admin["id"], token_hash(token)),
            )
    if admin and smtp_ready:
        try:
            base_url = os.getenv("PUBLIC_APP_URL", "http://localhost:3000").rstrip("/")
            link = f"{base_url}/admin?reset={token}"
            message = EmailMessage()
            message["Subject"] = "Redefinição de senha administrativa — Criattiva.sb"
            message["From"] = os.getenv("SMTP_FROM", os.getenv("SMTP_USER"))
            message["To"] = admin["email"]
            message.set_content(f"Olá, {admin['name']}. Use este link nos próximos 30 minutos para criar uma nova senha: {link}")
            host, port = os.getenv("SMTP_HOST"), int(os.getenv("SMTP_PORT", "587"))
            if os.getenv("SMTP_SECURE", "false").lower() == "true":
                with smtplib.SMTP_SSL(host, port, timeout=15) as mail:
                    mail.login(os.getenv("SMTP_USER"), os.getenv("SMTP_PASS"))
                    mail.send_message(message)
            else:
                with smtplib.SMTP(host, port, timeout=15) as mail:
                    mail.starttls()
                    mail.login(os.getenv("SMTP_USER"), os.getenv("SMTP_PASS"))
                    mail.send_message(message)
        except Exception:
            LOG.exception("Não foi possível enviar o link de redefinição de senha")
    return {"message": "Se este e-mail estiver cadastrado, enviaremos um link para redefinir a senha."}


@router.post("/admin/password/reset", summary="Redefinir senha da equipe com o link recebido")
def password_reset(body: dict = Body(...)):
    token = str(body.get("token") or "")
    password = str(body.get("password") or "")
    try:
        password_hash = hash_password(password)
    except ValueError:
        raise HTTPException(status_code=400, detail="A senha deve ter de 12 a 72 bytes.")
    with pool.connection() as connection:
        with connection.transaction():
            row = connection.execute(
                "SELECT id,admin_id FROM admin_password_resets WHERE token_hash=%s AND used_at IS NULL AND expires_at>now() FOR UPDATE",
                (token_hash(token),),
            ).fetchone()
            if not row or not token:
                raise HTTPException(status_code=400, detail="Este link expirou ou já foi usado. Solicite um novo.")
            admin = connection.execute("SELECT id,email FROM admins WHERE id=%s", (row["admin_id"],)).fetchone()
            connection.execute("UPDATE admins SET password_hash=%s,updated_at=now() WHERE id=%s", (password_hash, row["admin_id"]))
            connection.execute("UPDATE admin_password_resets SET used_at=now() WHERE admin_id=%s AND used_at IS NULL", (row["admin_id"],))
            connection.execute("DELETE FROM admin_sessions WHERE admin_id=%s", (row["admin_id"],))
            connection.execute(
                "INSERT INTO audit_logs(admin_id,actor_email,action,entity,entity_id,details,result) VALUES(%s,%s,'password_reset','admin',%s,%s,'success')",
                (admin["id"], admin["email"], str(admin["id"]), Jsonb({})),
            )
    return {"message": "Senha redefinida. Entre com sua nova senha."}


@router.get("/admin/me", summary="Dados do administrador conectado")
def admin_me(auth: dict = Depends(auth_required)):
    return {"admin": auth["admin"], "csrfToken": auth["session"]["csrf_token"]}


@router.post("/admin/logout", summary="Sair do painel")
def admin_logout(response: Response, auth: dict = Depends(write_auth)):
    admin = return_admin(auth)
    with pool.connection() as connection:
        connection.execute("DELETE FROM admin_sessions WHERE id=%s", (auth["session"]["session_id"],))
    audit(admin, "logout", "admin", admin["id"])
    response.delete_cookie(SESSION_COOKIE, path="/api", httponly=True, secure=IS_PRODUCTION, samesite="strict")
    return {"message": "Sessão encerrada."}


@router.post("/admin/password/change", summary="Trocar a própria senha")
def password_change(body: dict = Body(...), auth: dict = Depends(write_auth)):
    admin = return_admin(auth)
    current = str(body.get("currentPassword") or "")
    new_password = str(body.get("newPassword") or "")
    with pool.connection() as connection:
        row = connection.execute("SELECT password_hash FROM admins WHERE id=%s", (admin["id"],)).fetchone()
        if not row or not verify_password(current, row["password_hash"]):
            raise HTTPException(status_code=400, detail="A senha atual está incorreta.")
        try:
            new_hash = hash_password(new_password)
        except ValueError:
            raise HTTPException(status_code=400, detail="A nova senha deve ter de 12 a 72 bytes.")
        connection.execute("UPDATE admins SET password_hash=%s,updated_at=now() WHERE id=%s", (new_hash, admin["id"]))
        connection.execute("DELETE FROM admin_sessions WHERE admin_id=%s AND id<>%s", (admin["id"], auth["session"]["session_id"]))
    audit(admin, "password_change", "admin", admin["id"])
    return {"message": "Senha atualizada."}
