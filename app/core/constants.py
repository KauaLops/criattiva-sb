import re
from typing import Any

# Formato simples de e-mail usado em todo o sistema (cadastros, pedidos, orçamentos, equipe).
EMAIL_RE = re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+")
ROLE_LABELS = {"principal": "Administrador principal", "conteudo": "Administrador de conteúdo", "vendas": "Administrador de vendas"}
RESOURCES: dict[str, dict[str, Any]] = {
    "products": {"table": "products", "capability": "products", "fields": ["title", "slug", "description", "category_id", "price", "compare_at_price", "stock", "made_to_order", "custom_options", "images", "featured", "active"], "json": ["custom_options", "images"], "numeric": ["price", "compare_at_price", "stock"], "integer": ["stock"], "defaults": {"stock": 0}, "nullable": ["category_id", "compare_at_price"], "boolean": ["made_to_order", "featured", "active"]},
    "categories": {"table": "categories", "capability": "categories", "fields": ["name", "slug", "description", "sort_order", "active"], "numeric": ["sort_order"], "integer": ["sort_order"], "defaults": {"sort_order": 0}, "boolean": ["active"]},
    "news": {"table": "news", "capability": "news", "fields": ["title", "slug", "excerpt", "body", "category", "image_url", "video_url", "status", "publish_at", "featured"], "nullable": ["publish_at"], "boolean": ["featured"]},
    "banners": {"table": "banners", "capability": "banners", "fields": ["title", "description", "image_url", "button_text", "button_url", "placement", "active", "sort_order", "starts_at", "ends_at"], "numeric": ["sort_order"], "integer": ["sort_order"], "defaults": {"sort_order": 0}, "nullable": ["starts_at", "ends_at"], "boolean": ["active"]},
    "pages": {"table": "pages", "capability": "pages", "fields": ["title", "slug", "content", "image_url", "status"]},
    "customers": {"table": "customers", "capability": "customers", "fields": ["name", "email", "phone", "address"], "json": ["address"]},
    "orders": {"table": "orders", "capability": "orders", "fields": ["status", "payment_status", "notes"], "order": True, "noDelete": True, "noCreate": True},
    "quote_requests": {"table": "quote_requests", "capability": "quote_requests", "fields": ["status", "admin_notes"], "noCreate": True},
    "reviews": {"table": "reviews", "capability": "reviews", "fields": ["approved", "featured"], "boolean": ["approved", "featured"], "noCreate": True},
    "policies": {"table": "policies", "capability": "policies", "fields": ["policy_key", "title", "content"], "noDelete": True},
}
ORDER_STATUSES = ("aguardando_pagamento", "recebido", "em_producao", "enviado", "concluido", "cancelado")
PAYMENT_STATUSES = ("pendente", "pago", "reembolsado")
QUOTE_STATUSES = ("nova", "em_atendimento", "respondida", "concluida", "arquivada")
# Busca e filtros aceitos na listagem paginada do painel. "search" lista as colunas
# pesquisadas com ILIKE; "filters" aceita "boolean", "uuid" ou uma tupla de valores permitidos.
RESOURCE_LISTING: dict[str, dict[str, Any]] = {
    "products": {"search": ["title", "slug", "description"], "filters": {"active": "boolean", "featured": "boolean", "category_id": "uuid"}},
    "categories": {"search": ["name", "slug"], "filters": {"active": "boolean"}},
    "news": {"search": ["title", "slug", "excerpt", "category"], "filters": {"status": ("draft", "scheduled", "published")}},
    "banners": {"search": ["title", "description", "placement"], "filters": {"active": "boolean"}},
    "pages": {"search": ["title", "slug"], "filters": {"status": ("draft", "published")}},
    "customers": {"search": ["name", "email", "phone"], "filters": {}},
    "orders": {"search": ["order_number", "customer_name", "customer_email", "status"], "filters": {"status": ORDER_STATUSES, "payment_status": PAYMENT_STATUSES}},
    "quote_requests": {"search": ["name", "email", "phone", "details", "status"], "filters": {"status": QUOTE_STATUSES}},
    "reviews": {"search": ["customer_name", "comment"], "filters": {"approved": "boolean"}},
    "policies": {"search": ["policy_key", "title"], "filters": {}},
}
SETTINGS_KEYS = {"company", "branding", "home", "footer", "maintenance", "seo", "header_menu", "payments", "shipping", "automessages"}
IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}
RATE_WINDOWS = {"login": (8, 15 * 60), "recovery": (4, 60 * 60), "customer_login": (8, 15 * 60), "customer_register": (5, 60 * 60), "customer_verify": (10, 15 * 60), "customer_google": (10, 15 * 60), "customer_recovery": (4, 60 * 60), "customer_password_reset": (10, 15 * 60), "quote": (5, 60 * 60), "review": (5, 60 * 60), "review_photo": (20, 60 * 60), "review_helpful": (60, 60 * 60), "shipping_quote": (30, 60), "order": (10, 60 * 60), "card_payment": (8, 15 * 60)}


def image_matches_type(content: bytes, content_type: str) -> bool:
    """Confere a assinatura do arquivo, sem confiar só no tipo informado pelo navegador."""
    if content_type == "image/jpeg":
        return content.startswith(b"\xff\xd8\xff")
    if content_type == "image/png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if content_type == "image/gif":
        return content.startswith((b"GIF87a", b"GIF89a"))
    if content_type == "image/webp":
        return len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP"
    return False
