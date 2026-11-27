from fastapi import APIRouter
from fastapi.responses import FileResponse

from ...core.config import PUBLIC_DIR

router = APIRouter()


@router.get("/api/health")
def health():
    return {"status": "ok"}


@router.get("/admin")
def admin_page():
    return FileResponse(PUBLIC_DIR / "admin.html")


@router.get("/novidades")
def news_page():
    return FileResponse(PUBLIC_DIR / "news.html")


@router.get("/pagina/{slug}")
def content_page(slug: str):
    return FileResponse(PUBLIC_DIR / "page.html")
