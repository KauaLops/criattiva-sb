import uuid

from fastapi import APIRouter, Body, Depends, File, HTTPException, Request, UploadFile

from ...core.config import UPLOAD_DIR
from ...core.constants import IMAGE_TYPES, image_matches_type
from ...core.dependencies import auth_required, write_auth
from ...db import pool
from ...security import require_capability
from ...services.admin_auth import return_admin
from ...services.admin_resources import AdminResourceService
from ...services.audit import audit
from ...services.resources import resource_or_404

router = APIRouter(tags=["Painel: registros"])
service = AdminResourceService(pool)


def authorize(resource: str, auth: dict) -> tuple[dict, dict]:
    """Confere se a seção existe e se o administrador pode acessá-la."""
    config = resource_or_404(resource)
    admin = return_admin(auth)
    require_capability(admin, config["capability"])
    return config, admin


@router.get("/admin/{resource}/trash", summary="Itens na lixeira de uma seção")
def trash(resource: str, auth: dict = Depends(auth_required)):
    config, _admin = authorize(resource, auth)
    return service.trash(resource, config)


@router.post("/admin/media", status_code=201, summary="Enviar imagem")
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


@router.get("/admin/{resource}", summary="Listar registros de uma seção (com paginação opcional)")
def list_resource(resource: str, request: Request, auth: dict = Depends(auth_required)):
    """Lista registros ativos.

    Sem parâmetros devolve até 500 itens (formato antigo). Com ?page= devolve
    {items,total,page,per_page,pages} e aceita per_page (até 100), q (busca) e os filtros
    definidos em RESOURCE_LISTING (ex.: status, active, approved).
    """
    config, _admin = authorize(resource, auth)
    return service.list_records(resource, config, request.query_params)


@router.post("/admin/{resource}", status_code=201, summary="Criar registro")
def create_resource(resource: str, body: dict = Body(...), auth: dict = Depends(write_auth)):
    config, admin = authorize(resource, auth)
    return service.create(resource, config, body, admin)


@router.put("/admin/{resource}/{record_id}", summary="Atualizar registro")
def update_resource(resource: str, record_id: str, body: dict = Body(...), auth: dict = Depends(write_auth)):
    config, admin = authorize(resource, auth)
    return service.update(resource, config, record_id, body, admin)


@router.delete("/admin/{resource}/{record_id}", summary="Mover registro para a lixeira")
def delete_resource(resource: str, record_id: str, auth: dict = Depends(write_auth)):
    config, admin = authorize(resource, auth)
    return service.delete(resource, config, record_id, admin)


@router.patch("/admin/{resource}/{record_id}/restore", summary="Restaurar registro da lixeira")
def restore_resource(resource: str, record_id: str, auth: dict = Depends(write_auth)):
    config, admin = authorize(resource, auth)
    return service.restore(resource, config, record_id, admin)


@router.get("/admin/orders/{order_id}/history", summary="Histórico de andamento de um pedido")
def order_history(order_id: str, auth: dict = Depends(auth_required)):
    admin = return_admin(auth)
    require_capability(admin, "orders")
    return service.order_history(order_id)
