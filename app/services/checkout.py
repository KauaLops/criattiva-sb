"""Regras do checkout: formas de pagamento e entrega, estoque, personalização, total e criação do pedido."""
import logging
import secrets
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from ..core import config as app_config
from ..core.errors import DomainError
from ..repositories.card_payments import CardPaymentRepository
from ..repositories.orders import OrderRepository
from ..repositories.settings import SettingsRepository
from ..schemas.orders import CheckoutRequest, OrderLine
from . import mercadopago
from .card_payments import card_checkout_info, is_card_method
from .pix import build_pix_payload, is_pix_method, pix_qr_data_url, pix_receiver, without_pix
from .shipping import available_shipping_methods, calculate_shipping

DEFAULT_PAYMENTS = ["Pix", "Cartão", "Dinheiro"]
NON_PIX_FALLBACK = ["Cartão", "Dinheiro"]
DELIVERY_PREFIXES = ("entrega", "retirada", "busca na loja")
PAYMENT_PREFIXES = ("pix", "cartao", "dinheiro")
MAX_CUSTOMIZATION_LENGTH = 1000
DEFAULT_ORDER_MESSAGE = "Pedido recebido. Nossa equipe confirmará o pagamento e a entrega."
PIX_ORDER_MESSAGE = "O pedido foi enviado à loja. A equipe confirmará o pagamento Pix manualmente."
PIX_ONLINE_ORDER_MESSAGE = "Pague com o Pix abaixo. Assim que o pagamento cair, o pedido é confirmado automaticamente."
# Prazo para pagar o Pix gerado no Mercado Pago. Depois disso o pedido é cancelado e o estoque volta.
PIX_EXPIRATION = timedelta(hours=24)
LOG = logging.getLogger("criattiva.checkout")
CARD_MAINTENANCE_MESSAGE = "O pagamento com cartão está em manutenção. Escolha Pix ou dinheiro para finalizar o pedido."
CARD_ORDER_MESSAGE = "Pedido criado. Falta só pagar com o cartão no formulário seguro do Mercado Pago."


def is_cash_method(name) -> bool:
    return _normalized(name).startswith("dinheiro")


def card_in_maintenance() -> bool:
    return app_config.CARD_PAYMENTS_MAINTENANCE


def _money_br(value) -> str:
    return f"R$ {value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _normalized(value) -> str:
    return unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode("ascii").strip().casefold()


def _method_names(methods) -> list:
    if not isinstance(methods, list):
        return []
    return [item if isinstance(item, str) else item.get("name") for item in methods if isinstance(item, (str, dict))]


def allowed_payment_methods(payment_config) -> list:
    """Formas de pagamento que a loja aceita agora. Mesma regra para a vitrine e para o checkout."""
    config = payment_config if isinstance(payment_config, dict) else {}
    methods = config.get("methods", DEFAULT_PAYMENTS)
    names = _method_names(methods) if isinstance(methods, list) else list(DEFAULT_PAYMENTS)
    names = [name for name in names if not _normalized(name).startswith(DELIVERY_PREFIXES)]
    if not names or (len(names) == 1 and str(names[0] or "").strip().casefold() == "a combinar"):
        names = list(DEFAULT_PAYMENTS)
    if pix_receiver(config) is None and not mercadopago.api_enabled():
        # Sem Mercado Pago e sem chave, nome e cidade válidos no painel, o Pix não é oferecido.
        names = without_pix(names, NON_PIX_FALLBACK)
    return names


def allowed_shipping_methods(shipping_config: dict) -> list:
    names = _method_names(available_shipping_methods(shipping_config))
    names = [name for name in names if not _normalized(name).startswith(PAYMENT_PREFIXES)]
    return names or ["A combinar"]


def build_order_lines(request: CheckoutRequest, products: dict) -> list[OrderLine]:
    """Valida as personalizações de cada item e monta as linhas do pedido com o preço do banco."""
    lines = []
    for item in request.items:
        product = products[item.product_id]
        lines.append(OrderLine(
            product_id=str(product["id"]),
            title=product["title"],
            slug=product["slug"],
            quantity=item.quantity,
            unit_price=product["price"],
            made_to_order=bool(product["made_to_order"]),
            customizations=validate_customizations(product, item.customizations),
        ))
    return lines


def validate_customizations(product: dict, custom_input: dict) -> dict:
    definitions = product["custom_options"] if isinstance(product["custom_options"], list) else []
    allowed = {str(option.get("name") or "").strip() for option in definitions if isinstance(option, dict) and option.get("name")}
    if set(custom_input) - allowed:
        raise DomainError(f"Uma personalização de {product['title']} não é válida.")
    customizations = {}
    for option in definitions:
        if not isinstance(option, dict):
            continue
        option_name = str(option.get("name") or "").strip()
        if not option_name:
            continue
        value = str(custom_input.get(option_name) or "").strip()
        if option.get("required") is not False and not value:
            raise DomainError(f"Preencha {option_name} para {product['title']}.")
        if len(value) > MAX_CUSTOMIZATION_LENGTH:
            raise DomainError(f"A personalização {option_name} está muito longa.")
        choices = option.get("options")
        if value and option.get("type") == "select" and isinstance(choices, list) and value not in [str(choice) for choice in choices]:
            raise DomainError(f"A opção escolhida em {option_name} não está disponível.")
        if value:
            customizations[option_name] = value
    return customizations


def new_order_number() -> str:
    return f"CR-{datetime.now(timezone.utc):%Y%m%d}-{secrets.token_hex(3).upper()}"


@dataclass
class PlacedOrder:
    order: dict
    message: str
    subtotal: Decimal
    shipping_total: Decimal
    pix: dict | None
    card: dict | None = None

    def to_response(self) -> dict:
        response = {"message": self.message, "subtotal": float(self.subtotal), "shipping_total": float(self.shipping_total), **self.order}
        if self.pix is not None:
            response["pix"] = self.pix
        if self.card is not None:
            response["card"] = self.card
        return response


class CheckoutService:
    def __init__(self, pool):
        self.pool = pool

    def place_order(self, request: CheckoutRequest, customer_id) -> PlacedOrder:
        if is_card_method(request.payment_method) and card_in_maintenance():
            raise DomainError(CARD_MAINTENANCE_MESSAGE)
        # O frete consulta o CEP fora da transação, para não segurar bloqueios durante a chamada externa.
        with self.pool.connection() as connection:
            shipping_config = SettingsRepository(connection).get_dict("shipping")
        address = dict(request.customer.address)
        quote = calculate_shipping(address, shipping_config, request.shipping_method)
        if quote["city"] and quote["state"]:
            address["city"], address["state"] = quote["city"], quote["state"]

        with self.pool.connection() as connection:
            with connection.transaction():
                settings = SettingsRepository(connection)
                orders = OrderRepository(connection)
                if settings.get_dict("shipping") != shipping_config:
                    raise DomainError("As opções de entrega mudaram. Atualize o frete e tente novamente.", 409)
                payment_config = settings.get("payments")
                if request.payment_method not in allowed_payment_methods(payment_config) or request.shipping_method not in allowed_shipping_methods(shipping_config):
                    raise DomainError("A forma de pagamento ou entrega selecionada não está disponível.")

                products = self._reserve_stock(orders, request.quantities)
                lines = build_order_lines(request, products)
                subtotal = sum((line.line_total for line in lines), Decimal("0.00"))
                total = subtotal + quote["fee"]
                cash = is_cash_method(request.payment_method)
                change_for = request.cash_change_for if cash else None
                if change_for and change_for < total:
                    raise DomainError(f"O troco precisa ser para um valor igual ou maior que o total do pedido ({_money_br(total)}).")

                customer = request.customer
                orders.update_customer_contact(customer_id, customer.name, customer.email, customer.phone, address)
                order_number = new_order_number()
                is_pix = is_pix_method(request.payment_method)
                # Com o Mercado Pago configurado, o cartão é pago na hora; sem ele, continua combinado com a loja.
                online_card = is_card_method(request.payment_method) and mercadopago.card_payments_enabled()
                mp_pix = self._mercadopago_pix(payment_config, total, order_number, customer) if is_pix else None
                pix = (self._mercadopago_pix_details(mp_pix) if mp_pix else self._pix_details(payment_config, total, order_number)) if is_pix else None
                delivery = {
                    "address": address,
                    "phone": customer.phone,
                    "shipping_method": request.shipping_method,
                    "shipping_total": float(quote["fee"]),
                    "shipping_distance_km": float(quote["distance_km"]) if quote["distance_km"] is not None else None,
                }
                if cash:
                    delivery["cash_change_for"] = float(change_for) if change_for else None
                order = orders.insert_order(
                    order_number=order_number, customer_id=customer_id, name=customer.name, email=customer.email,
                    total=total, items=[line.to_json() for line in lines], delivery=delivery, payment_method=request.payment_method,
                    status="aguardando_pagamento" if online_card or mp_pix else "recebido",
                )
                if mp_pix:
                    CardPaymentRepository(connection).save(order["id"], mp_pix)
                    note = f"Pedido registrado; aguardando o Pix (pagamento {mp_pix.get('id')} no Mercado Pago)."
                elif is_pix:
                    note = "Pedido registrado; aguardando confirmação manual do Pix."
                elif online_card:
                    note = "Pedido registrado; aguardando o pagamento com cartão no Mercado Pago."
                elif cash and change_for:
                    note = f"Pedido realizado pela loja virtual. Pagamento em dinheiro, troco para {_money_br(change_for)}."
                elif cash:
                    note = "Pedido realizado pela loja virtual. Pagamento em dinheiro, sem troco."
                else:
                    note = "Pedido realizado pela loja virtual."
                orders.insert_event(order["id"], "loja", None, order["status"], note)
                automessages = settings.get_dict("automessages")
                if mp_pix:
                    message = PIX_ONLINE_ORDER_MESSAGE
                elif is_pix:
                    message = PIX_ORDER_MESSAGE
                elif online_card:
                    message = CARD_ORDER_MESSAGE
                else:
                    message = automessages.get("orderReceived") or DEFAULT_ORDER_MESSAGE
        card = card_checkout_info(order) if online_card else None
        return PlacedOrder(order=order, message=message, subtotal=subtotal, shipping_total=quote["fee"], pix=pix, card=card)

    @staticmethod
    def _reserve_stock(orders: OrderRepository, quantities: dict[str, int]) -> dict:
        rows = orders.lock_products(quantities)
        if len(rows) != len(quantities) or any(not row["active"] for row in rows):
            raise DomainError("Um produto não está mais disponível. Atualize seu carrinho.")
        for row in rows:
            count = quantities[str(row["id"])]
            if row["made_to_order"]:
                continue
            if row["stock"] < count:
                raise DomainError(f"Estoque insuficiente para {row['title']}.")
            orders.decrement_stock(row["id"], count)
        return {str(row["id"]): row for row in rows}

    @staticmethod
    def _mercadopago_pix(payment_config, total: Decimal, order_number: str, customer) -> dict | None:
        """Gera o Pix no Mercado Pago (confirmação automática pelo webhook).

        Sem Access Token, usa o Pix estático do painel. Se o Mercado Pago falhar e houver Pix estático
        configurado, usa ele (confirmação manual) para não perder a venda.
        """
        if not mercadopago.api_enabled():
            return None
        try:
            payment = mercadopago.create_pix_payment(
                amount=total, order_number=order_number, payer_email=customer.email, payer_name=customer.name,
                expires_at=datetime.now(timezone.utc) + PIX_EXPIRATION,
            )
        except DomainError:
            if pix_receiver(payment_config) is None:
                raise
            LOG.warning("Pix do Mercado Pago indisponível para o pedido %s; usando o Pix estático do painel.", order_number)
            return None
        if not CheckoutService._mercadopago_pix_details(payment):
            if pix_receiver(payment_config) is None:
                raise DomainError("O Mercado Pago não devolveu o QR Code do Pix. Tente novamente em instantes.", 502)
            LOG.warning("Mercado Pago não devolveu o QR Code do Pix do pedido %s; usando o Pix estático.", order_number)
            return None
        return payment

    @staticmethod
    def _mercadopago_pix_details(payment: dict) -> dict | None:
        data = (payment.get("point_of_interaction") or {}).get("transaction_data") or {}
        if not data.get("qr_code") or not data.get("qr_code_base64"):
            return None
        return {
            "qr_code": f"data:image/png;base64,{data['qr_code_base64']}",
            "payload": data["qr_code"],
            "pix_key": "",
            "automatic": True,
            "ticket_url": data.get("ticket_url") or "",
            "expires_at": payment.get("date_of_expiration"),
        }

    @staticmethod
    def _pix_details(payment_config, total: Decimal, order_number: str) -> dict:
        receiver = pix_receiver(payment_config)
        payload = build_pix_payload(receiver["key"], receiver["name"], receiver["city"], total, order_number)
        return {"qr_code": pix_qr_data_url(payload), "payload": payload, "pix_key": receiver["key"]}
