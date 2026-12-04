import re
import uuid

from fastapi import APIRouter, Body, Depends, HTTPException, Request

from ...db import pool
from ...core.constants import EMAIL_RE
from ...core.customer_dependencies import customer_write_auth
from ...repositories.settings import SettingsRepository
from ...schemas.card_payments import CardPaymentRequest
from ...schemas.orders import CheckoutRequest
from ...services import mercadopago
from ...services.card_payments import CardPaymentService
from ...services.checkout import CARD_MAINTENANCE_MESSAGE, CheckoutService, allowed_payment_methods, card_in_maintenance
from ...services.pix import pix_receiver
from ...services.rate_limit import rate_check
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
    if not name or len(name) > 160 or len(comment) < 3 or len(comment) > 2000 or rating < 0 or rating > 5:
        raise HTTPException(status_code=400, detail="Escolha uma nota de 0 a 5 estrelas e escreva seu comentário.")
    with pool.connection() as connection:
        if product_id:
            try:
                product_id = uuid.UUID(str(product_id))
            except ValueError:
                raise HTTPException(status_code=400, detail="Produto inválido.")
            exists = connection.execute("SELECT 1 FROM products WHERE id=%s AND active=true AND deleted_at IS NULL", (product_id,)).fetchone()
            if not exists:
                raise HTTPException(status_code=404, detail="Produto não encontrado.")
        connection.execute(
            "INSERT INTO reviews(product_id,customer_account_id,customer_name,rating,comment) VALUES(%s,%s,%s,%s,%s)",
            (product_id, account["account_id"], name, rating, comment),
        )
    return {"message": "Obrigada pela avaliação! Ela poderá aparecer no carrossel após a revisão da equipe."}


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
        reviews = connection.execute(
            """SELECT r.customer_name,r.rating,r.comment
               FROM reviews r
               JOIN customer_accounts a ON a.id=r.customer_account_id AND a.email_verified_at IS NOT NULL
               WHERE r.approved=true AND r.featured=true AND r.deleted_at IS NULL
               ORDER BY r.created_at DESC LIMIT 12"""
        ).fetchall()
        categories = connection.execute("SELECT id,name,slug FROM categories WHERE active=true AND deleted_at IS NULL ORDER BY sort_order,name").fetchall()
        pages = connection.execute("SELECT title,slug FROM pages WHERE status='published' AND deleted_at IS NULL ORDER BY title").fetchall()
    config = {item["setting_key"]: item["value"] for item in settings}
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
    return {"settings": config, "products": products, "news": news, "banners": banners, "reviews": reviews, "categories": categories, "pages": pages}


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
