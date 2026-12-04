from fastapi import APIRouter
from fastapi.responses import FileResponse

from ...core.config import PUBLIC_DIR

router = APIRouter()
HTML_DIR = PUBLIC_DIR / "html"


@router.get("/")
def store_page():
    return FileResponse(HTML_DIR / "index.html")


@router.get("/produto/{slug}")
def product_page(slug: str):
    # A própria loja (index.html) monta a página do produto a partir do endereço.
    return FileResponse(HTML_DIR / "index.html")


@router.get("/admin")
def admin_page():
    return FileResponse(HTML_DIR / "admin.html")


@router.get("/novidades")
def news_page():
    return FileResponse(HTML_DIR / "news.html")


@router.get("/pagina/{slug}")
def content_page(slug: str):
    return FileResponse(HTML_DIR / "page.html")
