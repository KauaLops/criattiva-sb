import html
import json
import logging
import re

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse, HTMLResponse

from ...core.config import PUBLIC_DIR
from ...db import pool
from ...repositories.settings import SettingsRepository
from ...services.about_page import stored_about

router = APIRouter()
HTML_DIR = PUBLIC_DIR / "html"
LOG = logging.getLogger("criattiva.web")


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


@router.get("/sobre")
def about_page(request: Request):
    """Página Sobre Nós: a própria loja monta o conteúdo; aqui entram título, descrição, Open Graph e dados estruturados."""
    page = (HTML_DIR / "index.html").read_text(encoding="utf-8")
    try:
        with pool.connection() as connection:
            settings = SettingsRepository(connection).all()
    except Exception:  # sem banco, a página abre mesmo assim e mostra o aviso da loja
        LOG.warning("Não foi possível ler as configurações para o SEO da página Sobre Nós", exc_info=True)
        return HTMLResponse(page)
    return HTMLResponse(about_seo(page, settings, str(request.base_url).rstrip("/")))


def _absolute(url: str, base: str) -> str:
    url = str(url or "").strip()
    if url.startswith("/") and not url.startswith("//"):
        return base + url
    return url if url.startswith(("https://", "http://")) else ""


def about_seo(page: str, settings: dict, base: str) -> str:
    about = stored_about(settings.get("about"))
    company = settings.get("company") if isinstance(settings.get("company"), dict) else {}
    branding = settings.get("branding") if isinstance(settings.get("branding"), dict) else {}
    name = str(company.get("name") or "Criattiva.sb").strip()
    title = about["seo"]["title"] or f"Sobre Nós · {name}"
    description = about["seo"]["description"] or about["hero"]["subtitle"]
    url = f"{base}/sobre"
    image = _absolute(about["seo"]["image"] or about["hero"]["image"], base)
    logo = _absolute(branding.get("logo") or "/assets/criattiva-logo-horizontal.png", base)
    instagram = str(company.get("instagram") or "").strip()
    if instagram and not instagram.startswith("http"):
        instagram = f"https://instagram.com/{instagram.lstrip('@')}"
    organization = {"@type": "Organization", "name": name, "url": base + "/", "logo": logo, "description": description}
    if company.get("address"):
        organization["address"] = {"@type": "PostalAddress", "streetAddress": str(company["address"]), "addressCountry": "BR"}
    if company.get("phone") or company.get("whatsapp"):
        organization["telephone"] = str(company.get("phone") or company.get("whatsapp"))
    if company.get("email"):
        organization["email"] = str(company["email"])
    if instagram.startswith("https://"):
        organization["sameAs"] = [instagram]
    structured = {"@context": "https://schema.org", "@type": "AboutPage", "name": title, "url": url, "description": description, "mainEntity": organization}
    data = json.dumps(structured, ensure_ascii=False).replace("</", "<\\/")
    escape = lambda value: html.escape(str(value), quote=True)  # noqa: E731
    tags = [
        f'<link rel="canonical" href="{escape(url)}">',
        '<meta property="og:type" content="website">',
        f'<meta property="og:title" content="{escape(title)}">',
        f'<meta property="og:description" content="{escape(description)}">',
        f'<meta property="og:url" content="{escape(url)}">',
        f'<meta property="og:site_name" content="{escape(name)}">',
        '<meta property="og:locale" content="pt_BR">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<script type="application/ld+json">{data}</script>',
    ]
    if image:
        tags.insert(5, f'<meta property="og:image" content="{escape(image)}">')
    page = re.sub(r"<title>.*?</title>", lambda _match: f"<title>{escape(title)}</title>", page, count=1, flags=re.S)
    page = re.sub(r'<meta name="description" content="[^"]*">', lambda _match: f'<meta name="description" content="{escape(description)}">', page, count=1)
    return page.replace("</head>", "  " + "".join(tags) + "\n</head>", 1)
