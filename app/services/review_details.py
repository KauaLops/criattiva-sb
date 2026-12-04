"""Detalhes das avaliações de produto: etiquetas, fotos, variação comprada e votos de "Útil"."""

import hashlib
import hmac
import os
import re
import uuid

from fastapi import HTTPException

from ..core.config import UPLOAD_DIR

# Etiquetas que o cliente pode marcar ao avaliar. Ficam visíveis na página do produto com a contagem.
REVIEW_TAGS = [
    "Ótimo acabamento",
    "Personalização perfeita",
    "Igual à foto",
    "Cores bonitas",
    "Bem embalado",
    "Chegou rápido",
    "Ótimo presente",
    "Vale o preço",
    "Atendimento atencioso",
    "Compraria de novo",
    "Demorou para chegar",
    "Diferente do esperado",
]
MAX_TAGS = 5
MAX_PHOTOS = 3
PHOTO_MAX_BYTES = 5 * 1024 * 1024
PHOTO_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
REVIEW_UPLOAD_DIR = UPLOAD_DIR / "reviews"
PHOTO_URL = re.compile(r"^/uploads/reviews/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.(?:jpg|png|webp))$")


def clean_tags(value) -> list[str]:
    if value in (None, ""):
        return []
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise HTTPException(status_code=400, detail="Confira as etiquetas da avaliação.")
    tags = list(dict.fromkeys(item.strip() for item in value))
    if any(tag not in REVIEW_TAGS for tag in tags):
        raise HTTPException(status_code=400, detail="Escolha as etiquetas da lista.")
    if len(tags) > MAX_TAGS:
        raise HTTPException(status_code=400, detail=f"Escolha até {MAX_TAGS} etiquetas.")
    return tags


def clean_photos(value) -> list[str]:
    """Aceita só fotos enviadas pela própria loja (POST /public/reviews/photos) que existem no disco."""
    if value in (None, ""):
        return []
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise HTTPException(status_code=400, detail="Confira as fotos da avaliação.")
    photos = list(dict.fromkeys(value))
    if len(photos) > MAX_PHOTOS:
        raise HTTPException(status_code=400, detail=f"Envie até {MAX_PHOTOS} fotos.")
    for url in photos:
        match = PHOTO_URL.match(url)
        if not match or not (REVIEW_UPLOAD_DIR / match.group(1)).is_file():
            raise HTTPException(status_code=400, detail="Uma das fotos não foi encontrada. Envie de novo.")
    return photos


def save_photo(content: bytes, content_type: str) -> str:
    REVIEW_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4()}{PHOTO_TYPES[content_type]}"
    (REVIEW_UPLOAD_DIR / filename).write_bytes(content)
    return f"/uploads/reviews/{filename}"


def purchased_variant(connection, customer_id, product_id, custom_options) -> dict:
    """Opções de lista (ex.: cor, tamanho) do pedido mais recente do cliente com este produto.

    Textos livres da personalização (nomes, frases, datas) nunca entram: podem ter dados pessoais.
    """
    selectable = {
        str(option.get("name") or "").strip()
        for option in (custom_options if isinstance(custom_options, list) else [])
        if isinstance(option, dict) and option.get("type") == "select" and option.get("name")
    }
    if not selectable or not customer_id:
        return {}
    row = connection.execute(
        """SELECT item->'customizations' AS customizations
             FROM orders o CROSS JOIN LATERAL jsonb_array_elements(CASE WHEN jsonb_typeof(o.items)='array' THEN o.items ELSE '[]'::jsonb END) item
            WHERE o.customer_id=%s AND o.deleted_at IS NULL AND o.status<>'cancelado' AND item->>'product_id'=%s::text
            ORDER BY o.created_at DESC LIMIT 1""",
        (customer_id, product_id),
    ).fetchone()
    chosen = row["customizations"] if row and isinstance(row["customizations"], dict) else {}
    return {name: str(value)[:80] for name, value in chosen.items() if name in selectable and value}


def voter_hash(account_id, host: str, user_agent: str) -> str:
    """Código do votante: a conta do cliente quando ele está logado, senão endereço + navegador."""
    secret = os.getenv("SESSION_SECRET") or "criattiva-sb-development-only"
    source = f"conta:{account_id}" if account_id else f"visitante:{host}:{user_agent[:200]}"
    return hmac.new(secret.encode(), source.encode(), hashlib.sha256).hexdigest()


def tag_counts(reviews: list[dict]) -> list[dict]:
    counts: dict[str, int] = {}
    for review in reviews:
        for tag in review.get("tags") or []:
            counts[tag] = counts.get(tag, 0) + 1
    return [{"tag": tag, "count": count} for tag, count in sorted(counts.items(), key=lambda item: (-item[1], REVIEW_TAGS.index(item[0]) if item[0] in REVIEW_TAGS else 99))]
