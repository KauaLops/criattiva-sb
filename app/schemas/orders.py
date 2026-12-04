"""DTOs do checkout: convertem o JSON recebido em objetos validados e tipados.

A conversão é feita à mão (e não com modelos Pydantic no parâmetro da rota) para manter
as mensagens e o status 400 que a loja já mostra ao cliente.
"""
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal

from ..core.constants import EMAIL_RE
from ..core.errors import DomainError

MAX_CART_ITEMS = 30
MAX_QUANTITY_PER_PRODUCT = 50
ADDRESS_LIMITS = {"street": 160, "number": 30, "zip": 20, "neighborhood": 100, "city": 100, "state": 30, "complement": 120}


@dataclass(frozen=True)
class CartItem:
    product_id: str
    quantity: int
    customizations: dict = field(default_factory=dict)


@dataclass
class CheckoutCustomer:
    name: str
    email: str
    phone: str
    address: dict


@dataclass
class CheckoutRequest:
    customer: CheckoutCustomer
    items: list[CartItem]
    shipping_method: str
    payment_method: str
    # Pagamento em dinheiro: None = não informado, 0 = não precisa de troco, valor = troco para quanto.
    cash_change_for: Decimal | None = None

    @property
    def quantities(self) -> dict[str, int]:
        totals: dict[str, int] = defaultdict(int)
        for item in self.items:
            totals[item.product_id] += item.quantity
        return dict(totals)

    @classmethod
    def from_payload(cls, body: dict, account_email: str) -> "CheckoutRequest":
        customer = body.get("customer") or {}
        if not isinstance(customer, dict):
            raise DomainError("Dados do cliente inválidos.")
        address = customer.get("address") or {}
        if not isinstance(address, dict):
            raise DomainError("Endereço inválido.")
        parsed_customer = CheckoutCustomer(
            name=str(customer.get("name") or "").strip(),
            email=account_email,
            phone=str(customer.get("phone") or "").strip(),
            address=address,
        )
        _validate_customer(parsed_customer)
        requested = body.get("items")
        if not isinstance(requested, list) or not requested or len(requested) > MAX_CART_ITEMS:
            raise DomainError("Confira seus dados e os itens do carrinho.")
        request = cls(
            customer=parsed_customer,
            items=[_parse_item(item) for item in requested],
            shipping_method=str(body.get("shippingMethod") or "A combinar"),
            payment_method=str(body.get("paymentMethod") or ""),
            cash_change_for=_parse_cash_change(body.get("cashChangeFor")),
        )
        if any(total > MAX_QUANTITY_PER_PRODUCT for total in request.quantities.values()):
            raise DomainError(f"A quantidade por produto não pode passar de {MAX_QUANTITY_PER_PRODUCT} unidades.")
        return request


def _parse_cash_change(value) -> Decimal | None:
    """Aceita vazio (sem troco), número ou texto como "50", "50,00" ou "R$ 1.050,00"."""
    if value is None or value == "" or value is False:
        return None
    if isinstance(value, bool):
        raise DomainError("Informe o valor do troco.")
    text = str(value).strip().replace("R$", "").replace(" ", "")
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    try:
        amount = Decimal(text).quantize(Decimal("0.01"))
    except Exception:
        raise DomainError("Informe o valor do troco, por exemplo 50,00.")
    if not amount.is_finite() or amount < 0 or amount > Decimal("100000"):
        raise DomainError("Informe o valor do troco, por exemplo 50,00.")
    return amount


@dataclass
class OrderLine:
    product_id: str
    title: str
    slug: str
    quantity: int
    unit_price: Decimal
    made_to_order: bool
    customizations: dict

    @property
    def line_total(self) -> Decimal:
        return self.unit_price * self.quantity

    def to_json(self) -> dict:
        return {
            "product_id": self.product_id, "title": self.title, "slug": self.slug, "quantity": self.quantity,
            "unit_price": float(self.unit_price), "line_total": float(self.line_total),
            "made_to_order": self.made_to_order, "customizations": self.customizations,
        }


def _parse_item(item) -> CartItem:
    try:
        product_id = str(uuid.UUID(str(item.get("id"))))
        quantity = int(item.get("quantity"))
    except (ValueError, TypeError, AttributeError):
        raise DomainError("Um dos itens do carrinho é inválido.") from None
    if quantity < 1 or quantity > MAX_QUANTITY_PER_PRODUCT:
        raise DomainError("Um dos itens do carrinho é inválido.")
    customizations = item.get("customizations")
    return CartItem(product_id, quantity, customizations if isinstance(customizations, dict) else {})


def _validate_customer(customer: CheckoutCustomer) -> None:
    if not customer.name or len(customer.name) > 160:
        raise DomainError("Informe um nome de até 160 caracteres.")
    if len(customer.email) > 254 or not EMAIL_RE.fullmatch(customer.email):
        raise DomainError("Informe um e-mail válido.")
    if not customer.phone or len(customer.phone) > 40:
        raise DomainError("Informe um telefone de até 40 caracteres.")
    if not str(customer.address.get("street") or "").strip() or not str(customer.address.get("city") or "").strip():
        raise DomainError("Informe a rua e a cidade para a entrega.")
    for name, maximum in ADDRESS_LIMITS.items():
        value = customer.address.get(name, "")
        if not isinstance(value, str) or len(value) > maximum:
            raise DomainError("Confira os campos do endereço.")
