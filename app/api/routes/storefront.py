import re
import uuid

from fastapi import APIRouter, Body, Depends, File, HTTPException, Request, UploadFile

from ...core import config as app_config
from ...core.constants import EMAIL_RE, image_matches_type
from ...core.customer_dependencies import customer_write_auth
from ...db import pool
from ...models import Review
from ...repositories.reviews import ReviewRepository
from ...repositories.settings import SettingsRepository
from ...schemas.card_payments import CardPaymentRequest
from ...schemas.orders import CheckoutRequest
from ...services import mercadopago
from ...services.about_page import automatic_metrics, public_about, public_metrics, stored_about
from ...services.card_payments import CardPaymentService
from ...services.checkout import CARD_MAINTENANCE_MESSAGE, CheckoutService, allowed_payment_methods, card_in_maintenance
from ...services.pix import pix_receiver
from ...services.rate_limit import rate_check
from ...services.customer_auth import CUSTOMER_SESSION_COOKIE, get_customer
from ...services.review_details import (
    MAX_PHOTOS,
    MAX_TAGS,
    PHOTO_MAX_BYTES,
    PHOTO_TYPES,
    REVIEW_TAGS,
    clean_photos,
    clean_tags,
    purchased_variant,
    save_photo,
    tag_counts,
    voter_hash,
)
from ...services.shipping import available_shipping_methods, calculate_shipping

router = APIRouter(tags=["Loja: público"])


@router.post("/public/quotes", status_code=201, summary="Pedir orçamento")
def create_quote(request: Request, body: dict = Body(...)):
    rate_check(request, "quote")
    name = str(body.get("name") or "").strip()
    email = str(body.get("email") or "").strip().lower()
    phone = str(body.get("phone") or "").strip()
    details = str(body.get("details") or "").strip()
    if not name or len(name) > 160 or not EMAIL_RE.fullmatch(email) or len(email) > 254 or len(phone) > 40 or len(details) < 8 or len(details) > 5000:
        raise HTTPException(status_code=400, detail="Informe seu nome, e-mail e os detalhes da solicitação.")
    with pool.connection() as connection:
        row = connection.execute("INSERT INTO quote_requests(name,email,phone,details) VALUES(%s,%s,%s,%s) RETURNING id", (name[:160], email[:254], phone[:40], details)).fetchone()
    return {"message": "Recebemos sua solicitação. Nossa equipe entrará em contato.", "id": row["id"]}


@router.post("/public/reviews", status_code=201, summary="Enviar avaliação (fica em moderação)")
def create_review(request: Request, body: dict = Body(...), auth: dict = Depends(customer_write_auth)):
    rate_check(request, "review")
    account = auth["account"]
    name = str(account.get("name") or "").strip()
    comment = str(body.get("comment") or "").strip()
    raw_rating = body.get("rating")
    if isinstance(raw_rating, int) and not isinstance(raw_rating, bool):
        rating = raw_rating
    elif isinstance(raw_rating, str) and re.fullmatch(r"[0-5]", raw_rating):
        rating = int(raw_rating)
    else:
        rating = -1
    product_id = body.get("product_id") or None
    tags, photos, variant = clean_tags(body.get("tags")), clean_photos(body.get("photos")), {}
    if (tags or photos) and not product_id:
        raise HTTPException(status_code=400, detail="Etiquetas e fotos valem só para avaliações de produto.")
    if not name or len(name) > 160 or len(comment) < 3 or len(comment) > 2000 or rating < 0 or rating > 5:
        raise HTTPException(status_code=400, detail="Escolha uma nota de 0 a 5 estrelas e escreva seu comentário.")
    with pool.connection() as connection:
        reviews = ReviewRepository(connection)
        if not product_id and reviews.account_has_review(account["account_id"]):
            raise HTTPException(status_code=409, detail="Você já avaliou a Criattiva. Obrigada pelo carinho!")
        if product_id:
            try:
                product_id = uuid.UUID(str(product_id))
            except ValueError:
                raise HTTPException(status_code=400, detail="Produto inválido.")
            exists = connection.execute("SELECT custom_options FROM products WHERE id=%s AND active=true AND deleted_at IS NULL", (product_id,)).fetchone()
            if not exists:
                raise HTTPException(status_code=404, detail="Produto não encontrado.")
            if app_config.REVIEWS_REQUIRE_PURCHASE and not reviews.customer_bought_product(account["customer_id"], product_id):
                raise HTTPException(status_code=403, detail="Só quem já comprou este produto pode avaliá-lo. Depois que o pedido for pago, é só voltar aqui.")
            if reviews.account_has_product_review(account["account_id"], product_id):
                raise HTTPException(status_code=409, detail="Você já avaliou este produto. Obrigada pelo carinho!")
            if rating < 1:
                raise HTTPException(status_code=400, detail="Escolha uma nota de 1 a 5 estrelas.")
            variant = purchased_variant(connection, account["customer_id"], product_id, exists["custom_options"])
        reviews.insert(Review(product_id=product_id, customer_account_id=account["account_id"], customer_name=name, rating=rating, comment=comment, tags=tags, photos=photos, variant=variant))
    return {"message": "Obrigada pela avaliação! Ela aparece na loja assim que a nossa equipe aprovar."}


@router.post("/public/reviews/photos", status_code=201, summary="Enviar foto para a avaliação de um produto")
async def upload_review_photo(request: Request, image: UploadFile = File(...), auth: dict = Depends(customer_write_auth)):
    rate_check(request, "review_photo")
    content_type = image.content_type or ""
    if content_type not in PHOTO_TYPES:
        raise HTTPException(status_code=400, detail="Envie uma foto JPG, PNG ou WebP.")
    content = await image.read(PHOTO_MAX_BYTES + 1)
    if len(content) > PHOTO_MAX_BYTES:
        raise HTTPException(status_code=400, detail="A foto deve ter até 5 MB.")
    if not image_matches_type(content, content_type):
        raise HTTPException(status_code=400, detail="O arquivo enviado não é uma foto válida.")
    return {"url": save_photo(content, content_type)}


@router.post("/public/reviews/{review_id}/helpful", summary="Marcar uma avaliação de produto como útil")
def mark_review_helpful(review_id: str, request: Request):
    rate_check(request, "review_helpful")
    try:
        review_uuid = uuid.UUID(review_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Avaliação não encontrada.")
    account_id = None
    if request.cookies.get(CUSTOMER_SESSION_COOKIE):
        try:
            account_id = get_customer(request, pool)["account"]["account_id"]
        except HTTPException:
            account_id = None
    voter = voter_hash(account_id, request.client.host if request.client else "", request.headers.get("user-agent", ""))
    with pool.connection() as connection:
        total = ReviewRepository(connection).add_helpful_vote(review_uuid, voter)
    if total is None:
        raise HTTPException(status_code=404, detail="Avaliação não encontrada.")
    return {"helpful": total}


@router.post("/public/shipping-quote", summary="Calcular frete")
def quote_shipping(request: Request, body: dict = Body(...)):
    rate_check(request, "shipping_quote")
    address = body.get("address") or {}
    if not isinstance(address, dict):
        raise HTTPException(status_code=400, detail="Endereço inválido.")
    method = str(body.get("shippingMethod") or "").strip()
    if not method:
        raise HTTPException(status_code=400, detail="Selecione uma forma de entrega.")
    with pool.connection() as connection:
        shipping_config = SettingsRepository(connection).get_dict("shipping")
    if method not in available_shipping_methods(shipping_config):
        raise HTTPException(status_code=400, detail="A forma de entrega selecionada não está disponível.")
    quote = calculate_shipping(address, shipping_config, method)
    return {
        "shipping_total": float(quote["fee"]),
        "distance_km": float(quote["distance_km"]) if quote["distance_km"] is not None else None,
        "city": quote["city"],
        "state": quote["state"],
        "message": quote["message"],
    }


@router.post("/public/orders", status_code=201, summary="Finalizar pedido")
def create_order(request: Request, body: dict = Body(...), auth: dict = Depends(customer_write_auth)):
    rate_check(request, "order")
    checkout = CheckoutRequest.from_payload(body, account_email=auth["account"]["email"])
    placed = CheckoutService(pool).place_order(checkout, customer_id=auth["account"]["customer_id"])
    return placed.to_response()


@router.post("/public/orders/{order_id}/card-payment", summary="Pagar o pedido com cartão (Mercado Pago)")
def pay_order_with_card(order_id: str, request: Request, body: dict = Body(...), auth: dict = Depends(customer_write_auth)):
    """Recebe o token gerado pelo formulário do Mercado Pago e cobra o total do pedido. Nenhum dado do cartão passa pelo servidor."""
    rate_check(request, "card_payment")
    if card_in_maintenance():
        raise HTTPException(status_code=503, detail=CARD_MAINTENANCE_MESSAGE)
    payment = CardPaymentRequest.from_payload(body)
    return CardPaymentService(pool).pay(order_id, auth["account"]["customer_id"], payment)


@router.get("/public/products/{slug}", summary="Página do produto, com as avaliações de quem comprou")
def public_product(slug: str):
    with pool.connection() as connection:
        product = connection.execute(
            """SELECT p.id,p.title,p.slug,p.description,p.price,p.compare_at_price,p.stock,p.made_to_order,p.images,p.custom_options,
                      p.category_id,c.name AS category_name
               FROM products p LEFT JOIN categories c ON c.id=p.category_id AND c.deleted_at IS NULL
               WHERE p.slug=%s AND p.active=true AND p.deleted_at IS NULL""",
            (slug,),
        ).fetchone()
        if not product:
            raise HTTPException(status_code=404, detail="Produto não encontrado.")
        review_repository = ReviewRepository(connection)
        reviews = [_product_review(review, verified, helpful) for review, verified, helpful in review_repository.for_product(product["id"])]
        summary = review_repository.product_summary(product["id"])
    summary["tags"] = tag_counts(reviews)
    summary["withPhotos"] = sum(1 for review in reviews if review["photos"])
    summary["verified"] = sum(1 for review in reviews if review["verified_purchase"])
    return {
        "product": product,
        "reviews": reviews,
        "reviewSummary": summary,
        "reviewsRequirePurchase": app_config.REVIEWS_REQUIRE_PURCHASE,
        "reviewOptions": {"tags": REVIEW_TAGS, "maxTags": MAX_TAGS, "maxPhotos": MAX_PHOTOS},
    }


# O carrossel da home mostra só as melhores avaliações (4 e 5 estrelas). A média e as barras continuam com todas.
HOME_MIN_RATING = 4


@router.get("/public/home", summary="Dados da página inicial da loja")
def public_home():
    with pool.connection() as connection:
        settings = connection.execute("SELECT setting_key,value FROM store_settings").fetchall()
        products = connection.execute("SELECT id,title,slug,description,price,compare_at_price,stock,made_to_order,images,featured,category_id FROM products WHERE active=true AND deleted_at IS NULL ORDER BY featured DESC,created_at DESC LIMIT 12").fetchall()
        news = connection.execute("""SELECT id,title,slug,excerpt,category,image_url,video_url,publish_at,featured FROM news WHERE deleted_at IS NULL
          AND ((status='published' AND (publish_at IS NULL OR publish_at<=now())) OR (status='scheduled' AND publish_at<=now()))
          ORDER BY featured DESC,publish_at DESC NULLS LAST,created_at DESC LIMIT 4""").fetchall()
        banners = connection.execute("""SELECT id,title,description,image_url,button_text,button_url,placement FROM banners WHERE active=true AND deleted_at IS NULL
          AND (starts_at IS NULL OR starts_at<=now()) AND (ends_at IS NULL OR ends_at>=now()) ORDER BY sort_order ASC,created_at DESC""").fetchall()
        review_repository = ReviewRepository(connection)
        reviews = [_home_review(review, verified, product) for review, verified, product in review_repository.highlights(min_rating=HOME_MIN_RATING)]
        review_summary = {**review_repository.summary(), "distribution": review_repository.distribution()}
        categories = connection.execute("SELECT id,name,slug FROM categories WHERE active=true AND deleted_at IS NULL ORDER BY sort_order,name").fetchall()
        pages = connection.execute("SELECT title,slug FROM pages WHERE status='published' AND deleted_at IS NULL ORDER BY title").fetchall()
    config = {item["setting_key"]: item["value"] for item in settings}
    config.pop("about", None)  # a página Sobre Nós tem a própria rota (/public/about)
    payments = config.get("payments")
    config["pixEnabled"] = pix_receiver(payments) is not None or mercadopago.api_enabled()
    config["pixAutomatic"] = mercadopago.api_enabled()
    config["cardMaintenance"] = card_in_maintenance()
    config["cardOnline"] = mercadopago.card_payments_enabled() and not config["cardMaintenance"]
    if isinstance(payments, dict):
        # A vitrine mostra exatamente as formas de pagamento que o checkout aceita.
        config["payments"] = {**payments, "methods": allowed_payment_methods(payments)}
    if isinstance(config.get("shipping"), dict):
        config["shipping"] = {**config["shipping"], "methods": available_shipping_methods(config["shipping"])}
    return {"settings": config, "products": products, "news": news, "banners": banners, "reviews": reviews, "reviewSummary": review_summary, "categories": categories, "pages": pages}


@router.get("/public/about", summary="Página Sobre Nós: conteúdo, indicadores reais e avaliações aprovadas")
def public_about_page():
    with pool.connection() as connection:
        content = stored_about(SettingsRepository(connection).get("about"))
        metrics = public_metrics(content, automatic_metrics(connection))
        review_repository = ReviewRepository(connection)
        reviews = [_public_review(review, verified) for review, verified in review_repository.published(limit=content["testimonials"]["limit"])]
        review_summary = review_repository.summary()
    return {"about": public_about(content), "metrics": metrics, "reviews": reviews, "reviewSummary": review_summary}


def _public_name(full_name: str) -> str:
    """Mostra só o primeiro nome e a inicial do sobrenome ("Maria S.") para proteger a privacidade do cliente."""
    parts = full_name.split()
    if not parts:
        return "Cliente"
    return f"{parts[0]} {parts[-1][0].upper()}." if len(parts) > 1 else parts[0]


def _public_review(review: Review, verified_purchase: bool) -> dict:
    return {
        "customer_name": _public_name(review.customer_name),
        "rating": review.rating,
        "comment": review.comment,
        "created_at": review.created_at,
        "verified_purchase": verified_purchase,
    }


def _home_review(review: Review, verified_purchase: bool, product: dict | None) -> dict:
    return {
        **_public_review(review, verified_purchase),
        "tags": review.tags or [],
        "photos": review.photos or [],
        "product": product,
    }


def _product_review(review: Review, verified_purchase: bool, helpful: int) -> dict:
    return {
        **_public_review(review, verified_purchase),
        "id": review.id,
        "tags": review.tags or [],
        "photos": review.photos or [],
        "variant": review.variant or {},
        "helpful": helpful,
    }


@router.get("/public/news", summary="Novidades publicadas")
def public_news():
    with pool.connection() as connection:
        return connection.execute("""SELECT title,slug,excerpt,body,category,image_url,video_url,publish_at,featured FROM news WHERE deleted_at IS NULL
          AND ((status='published' AND (publish_at IS NULL OR publish_at<=now())) OR (status='scheduled' AND publish_at<=now()))
          ORDER BY featured DESC,publish_at DESC NULLS LAST,created_at DESC""").fetchall()


@router.get("/public/pages/{slug}", summary="Página institucional publicada")
def public_page(slug: str):
    with pool.connection() as connection:
        row = connection.execute("SELECT title,slug,content,image_url FROM pages WHERE slug=%s AND status='published' AND deleted_at IS NULL", (slug,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Página não encontrada.")
    return row


@router.get("/public/policies", summary="Termos e políticas")
def public_policies():
    with pool.connection() as connection:
        return connection.execute("SELECT policy_key,title,content,updated_at FROM policies ORDER BY title").fetchall()
