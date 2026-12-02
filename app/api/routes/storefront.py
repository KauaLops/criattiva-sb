import re
import secrets
import uuid
import unicodedata
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Body, Depends, HTTPException, Request
from psycopg.types.json import Jsonb

from ...db import pool
from ...core.customer_dependencies import customer_write_auth
from ...services.rate_limit import rate_check
from ...services.resources import as_uuid
from ...services.business_rules import validate_checkout_customer
from ...services.pix import build_pix_payload, is_pix_method, pix_qr_data_url, pix_receiver, without_pix
from ...services.shipping import ShippingCalculationError, available_shipping_methods, calculate_shipping

router = APIRouter()


@router.post("/api/public/quotes", status_code=201)
def create_quote(request: Request, body: dict = Body(...)):
    rate_check(request, "quote")
    name = str(body.get("name") or "").strip()
    email = str(body.get("email") or "").strip().lower()
    phone = str(body.get("phone") or "").strip()
    details = str(body.get("details") or "").strip()
    if not name or len(name) > 160 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(email) > 254 or len(phone) > 40 or len(details) < 8 or len(details) > 5000:
        raise HTTPException(status_code=400, detail="Informe seu nome, e-mail e os detalhes da solicitação.")
    with pool.connection() as connection:
        row = connection.execute("INSERT INTO quote_requests(name,email,phone,details) VALUES(%s,%s,%s,%s) RETURNING id", (name[:160], email[:254], phone[:40], details)).fetchone()
    return {"message": "Recebemos sua solicitação. Nossa equipe entrará em contato.", "id": row["id"]}


@router.post("/api/public/reviews", status_code=201)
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


@router.post("/api/public/shipping-quote")
def quote_shipping(request: Request, body: dict = Body(...)):
    rate_check(request, "shipping_quote")
    address = body.get("address") or {}
    if not isinstance(address, dict):
        raise HTTPException(status_code=400, detail="Endereço inválido.")
    method = str(body.get("shippingMethod") or "").strip()
    if not method:
        raise HTTPException(status_code=400, detail="Selecione uma forma de entrega.")
    with pool.connection() as connection:
        row = connection.execute("SELECT value FROM store_settings WHERE setting_key='shipping'").fetchone()
    shipping_config = (row or {}).get("value")
    if not isinstance(shipping_config, dict):
        shipping_config = {}
    valid_methods = available_shipping_methods(shipping_config)
    if method not in valid_methods:
        raise HTTPException(status_code=400, detail="A forma de entrega selecionada não está disponível.")
    try:
        quote = calculate_shipping(address, shipping_config, method)
    except ShippingCalculationError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error
    return {
        "shipping_total": float(quote["fee"]),
        "distance_km": float(quote["distance_km"]) if quote["distance_km"] is not None else None,
        "city": quote["city"],
        "state": quote["state"],
        "message": quote["message"],
    }


@router.post("/api/public/orders", status_code=201)
def create_order(request: Request, body: dict = Body(...), auth: dict = Depends(customer_write_auth)):
    rate_check(request, "order")
    customer = body.get("customer") or {}
    if not isinstance(customer, dict):
        raise HTTPException(status_code=400, detail="Dados do cliente inválidos.")
    name = str(customer.get("name") or "").strip()
    email = auth["account"]["email"]
    phone = str(customer.get("phone") or "").strip()
    address = customer.get("address") or {}
    if not isinstance(address, dict):
        raise HTTPException(status_code=400, detail="Endereço inválido.")
    validate_checkout_customer(name, email, phone, address)
    shipping = str(body.get("shippingMethod") or "A combinar")
    payment = str(body.get("paymentMethod") or "")
    requested = body.get("items")
    if not name or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or not isinstance(requested, list) or not requested or len(requested) > 30:
        raise HTTPException(status_code=400, detail="Confira seus dados e os itens do carrinho.")
    quantities: dict[str, int] = defaultdict(int)
    normalized = []
    for item in requested:
        try:
            product_id = str(uuid.UUID(str(item.get("id"))))
            quantity = int(item.get("quantity"))
        except (ValueError, TypeError, AttributeError):
            raise HTTPException(status_code=400, detail="Um dos itens do carrinho é inválido.")
        if quantity < 1 or quantity > 50:
            raise HTTPException(status_code=400, detail="Um dos itens do carrinho é inválido.")
        quantities[product_id] += quantity
        if quantities[product_id] > 50:
            raise HTTPException(status_code=400, detail="A quantidade por produto não pode passar de 50 unidades.")
        normalized.append({**item, "id": product_id, "quantity": quantity})

    with pool.connection() as connection:
        shipping_row_for_quote = connection.execute("SELECT value FROM store_settings WHERE setting_key='shipping'").fetchone()
    shipping_config_for_quote = (shipping_row_for_quote or {}).get("value")
    if not isinstance(shipping_config_for_quote, dict):
        shipping_config_for_quote = {}
    try:
        shipping_quote = calculate_shipping(address, shipping_config_for_quote, shipping)
    except ShippingCalculationError as error:
        raise HTTPException(status_code=error.status_code, detail=str(error)) from error
    shipping_total = shipping_quote["fee"]
    if shipping_quote["city"] and shipping_quote["state"]:
        address["city"] = shipping_quote["city"]
        address["state"] = shipping_quote["state"]

    with pool.connection() as connection:
        with connection.transaction():
            payment_row = connection.execute("SELECT value FROM store_settings WHERE setting_key='payments'").fetchone()
            shipping_row = connection.execute("SELECT value FROM store_settings WHERE setting_key='shipping'").fetchone()
            payment_config = (payment_row or {}).get("value")
            shipping_config = (shipping_row or {}).get("value")
            if not isinstance(shipping_config, dict):
                shipping_config = {}
            if shipping_config != shipping_config_for_quote:
                raise HTTPException(status_code=409, detail="As opções de entrega mudaram. Atualize o frete e tente novamente.")
            payment_methods = payment_config.get("methods", ["Pix", "Cartão", "Dinheiro"]) if isinstance(payment_config, dict) else ["Pix", "Cartão", "Dinheiro"]
            shipping_methods = available_shipping_methods(shipping_config if isinstance(shipping_config, dict) else {})
            if not isinstance(payment_methods, list):
                payment_methods = ["Pix", "Cartão", "Dinheiro"]
            if not isinstance(shipping_methods, list):
                shipping_methods = ["A combinar"]
            normalize_method = lambda item: unicodedata.normalize("NFKD", str(item or "")).encode("ascii", "ignore").decode("ascii").strip().casefold()
            valid_payments = [item if isinstance(item, str) else item.get("name") for item in payment_methods if isinstance(item, (str, dict))]
            valid_shipping = [item if isinstance(item, str) else item.get("name") for item in shipping_methods if isinstance(item, (str, dict))]
            valid_payments = [item for item in valid_payments if not normalize_method(item).startswith(("entrega", "retirada", "busca na loja"))]
            valid_shipping = [item for item in valid_shipping if not normalize_method(item).startswith(("pix", "cartao", "dinheiro"))]
            if not valid_shipping:
                valid_shipping = ["A combinar"]
            if len(valid_payments) == 1 and str(valid_payments[0] or "").strip().casefold() == "a combinar":
                valid_payments = ["Pix", "Cartão", "Dinheiro"]
            elif not valid_payments:
                valid_payments = ["Pix", "Cartão", "Dinheiro"]
            receiver = pix_receiver(payment_config)
            if receiver is None:
                # Sem chave, nome e cidade válidos no painel, o Pix não é oferecido.
                valid_payments = without_pix(valid_payments, ["Cartão", "Dinheiro"])
            if payment not in valid_payments or shipping not in valid_shipping:
                raise HTTPException(status_code=400, detail="A forma de pagamento ou entrega selecionada não está disponível.")
            is_pix = is_pix_method(payment)
            product_rows = connection.execute(
                "SELECT id,title,slug,price,stock,made_to_order,active,custom_options FROM products WHERE id=ANY(%s::uuid[]) AND deleted_at IS NULL FOR UPDATE",
                ([uuid.UUID(product_id) for product_id in quantities],),
            ).fetchall()
            if len(product_rows) != len(quantities) or any(not item["active"] for item in product_rows):
                raise HTTPException(status_code=400, detail="Um produto não está mais disponível. Atualize seu carrinho.")
            products = {str(item["id"]): item for item in product_rows}
            for product in product_rows:
                count = quantities[str(product["id"])]
                if not product["made_to_order"] and product["stock"] < count:
                    raise HTTPException(status_code=400, detail=f"Estoque insuficiente para {product['title']}.")
                if not product["made_to_order"]:
                    connection.execute("UPDATE products SET stock=stock-%s,updated_at=now() WHERE id=%s", (count, product["id"]))
            order_items = []
            total = Decimal("0.00")
            for requested_item in normalized:
                product = products[requested_item["id"]]
                definitions = product["custom_options"] if isinstance(product["custom_options"], list) else []
                custom_input = requested_item.get("customizations") if isinstance(requested_item.get("customizations"), dict) else {}
                allowed = {str(option.get("name") or "").strip() for option in definitions if isinstance(option, dict) and option.get("name")}
                if set(custom_input) - allowed:
                    raise HTTPException(status_code=400, detail=f"Uma personalização de {product['title']} não é válida.")
                customizations = {}
                for option in definitions:
                    if not isinstance(option, dict):
                        continue
                    option_name = str(option.get("name") or "").strip()
                    if not option_name:
                        continue
                    value = str(custom_input.get(option_name) or "").strip()
                    if option.get("required") is not False and not value:
                        raise HTTPException(status_code=400, detail=f"Preencha {option_name} para {product['title']}.")
                    if len(value) > 1000:
                        raise HTTPException(status_code=400, detail=f"A personalização {option_name} está muito longa.")
                    if value and option.get("type") == "select" and isinstance(option.get("options"), list) and value not in [str(item) for item in option["options"]]:
                        raise HTTPException(status_code=400, detail=f"A opção escolhida em {option_name} não está disponível.")
                    if value:
                        customizations[option_name] = value
                quantity = requested_item["quantity"]
                unit_price = product["price"]
                total += unit_price * quantity
                order_items.append({"product_id": str(product["id"]), "title": product["title"], "slug": product["slug"], "quantity": quantity, "unit_price": float(unit_price), "line_total": float(unit_price * quantity), "made_to_order": bool(product["made_to_order"]), "customizations": customizations})
            subtotal = total
            total += shipping_total
            customer_id = auth["account"]["customer_id"]
            connection.execute("UPDATE customers SET name=%s,email=%s,phone=%s,address=%s,updated_at=now() WHERE id=%s", (name, email, phone, Jsonb(address), customer_id))
            order_number = f"CR-{datetime.now(timezone.utc):%Y%m%d}-{secrets.token_hex(3).upper()}"
            pix_details = None
            delivery = {
                "address": address,
                "phone": phone,
                "shipping_method": shipping,
                "shipping_total": float(shipping_total),
                "shipping_distance_km": float(shipping_quote["distance_km"]) if shipping_quote["distance_km"] is not None else None,
            }
            if is_pix:
                pix_payload = build_pix_payload(receiver["key"], receiver["name"], receiver["city"], total, order_number)
                pix_details = {"qr_code": pix_qr_data_url(pix_payload), "payload": pix_payload, "pix_key": receiver["key"]}
            order = connection.execute(
                """INSERT INTO orders(order_number,customer_id,customer_name,customer_email,total,items,delivery,status,payment_method)
                   VALUES(%s,%s,%s,%s,%s,%s,%s,'recebido',%s) RETURNING id,order_number,total,status,payment_status""",
                (order_number, customer_id, name, email, total, Jsonb(order_items), Jsonb(delivery), payment),
            ).fetchone()
            initial_status = "recebido"
            initial_note = "Pedido registrado; aguardando confirmação manual do Pix." if is_pix else "Pedido realizado pela loja virtual."
            connection.execute(
                "INSERT INTO order_events(order_id,actor_email,old_status,new_status,note) VALUES(%s,'loja',NULL,%s,%s)",
                (order["id"], initial_status, initial_note),
            )
            message_row = connection.execute("SELECT value->>'orderReceived' AS message FROM store_settings WHERE setting_key='automessages'").fetchone()
            message = "O pedido foi enviado à loja. A equipe confirmará o pagamento Pix manualmente." if is_pix else (message_row or {}).get("message") or "Pedido recebido. Nossa equipe confirmará o pagamento e a entrega."
    response = {"message": message, "subtotal": float(subtotal), "shipping_total": float(shipping_total), **order}
    if is_pix:
        response["pix"] = pix_details
    return response


@router.get("/api/public/home")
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
    config["pixEnabled"] = pix_receiver(payments) is not None
    if isinstance(payments, dict) and not config["pixEnabled"]:
        methods = payments.get("methods") if isinstance(payments.get("methods"), list) else []
        if len(methods) == 1 and str(methods[0]).strip().casefold() == "a combinar":
            methods = ["Pix", "Cartão", "Dinheiro"]  # o checkout trata "A combinar" como as três opções padrão
        config["payments"] = {**payments, "methods": without_pix(methods, ["Cartão", "Dinheiro"])}
    if isinstance(config.get("shipping"), dict):
        config["shipping"] = {**config["shipping"], "methods": available_shipping_methods(config["shipping"])}
    return {"settings": config, "products": products, "news": news, "banners": banners, "reviews": reviews, "categories": categories, "pages": pages}


@router.get("/api/public/news")
def public_news():
    with pool.connection() as connection:
        return connection.execute("""SELECT title,slug,excerpt,body,category,image_url,video_url,publish_at,featured FROM news WHERE deleted_at IS NULL
          AND ((status='published' AND (publish_at IS NULL OR publish_at<=now())) OR (status='scheduled' AND publish_at<=now()))
          ORDER BY featured DESC,publish_at DESC NULLS LAST,created_at DESC""").fetchall()


@router.get("/api/public/pages/{slug}")
def public_page(slug: str):
    with pool.connection() as connection:
        row = connection.execute("SELECT title,slug,content,image_url FROM pages WHERE slug=%s AND status='published' AND deleted_at IS NULL", (slug,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Página não encontrada.")
    return row


@router.get("/api/public/policies")
def public_policies():
    with pool.connection() as connection:
        return connection.execute("SELECT policy_key,title,content,updated_at FROM policies ORDER BY title").fetchall()
