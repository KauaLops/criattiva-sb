import re
import unicodedata
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urlsplit

from fastapi import HTTPException

ORDER_STATUS_TRANSITIONS = {
    "aguardando_pagamento": {"aguardando_pagamento", "recebido", "cancelado"},
    "recebido": {"recebido", "em_producao", "cancelado"},
    "em_producao": {"em_producao", "enviado", "cancelado"},
    "enviado": {"enviado", "concluido"},
    "concluido": {"concluido"},
    "cancelado": {"cancelado"},
}

PAYMENT_STATUS_TRANSITIONS = {
    "pendente": {"pendente", "pago"},
    "pago": {"pago", "reembolsado"},
    "reembolsado": {"reembolsado"},
}

OPTION_TYPES = {"text", "textarea", "select"}
MAX_PRODUCT_IMAGES = 12
MAX_CUSTOM_OPTIONS = 10


def validate_product_payload(payload: dict, current: dict | None = None) -> None:
    price = payload.get("price", (current or {}).get("price", Decimal("0")))
    compare_at_price = payload.get("compare_at_price", (current or {}).get("compare_at_price"))
    try:
        price = Decimal(str(price))
        compare_at_price = Decimal(str(compare_at_price)) if compare_at_price is not None else None
    except (InvalidOperation, ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Informe preços válidos para o produto.")
    if not price.is_finite() or price < 0:
        raise HTTPException(status_code=400, detail="O preço do produto não pode ser negativo.")
    if compare_at_price is not None and (not compare_at_price.is_finite() or compare_at_price <= price):
        raise HTTPException(status_code=400, detail="O preço anterior deve ser maior que o preço atual.")

    images = _json_value(payload.get("images", (current or {}).get("images", [])))
    if not isinstance(images, list) or len(images) > MAX_PRODUCT_IMAGES or any(not isinstance(item, str) or not item.strip() for item in images):
        raise HTTPException(status_code=400, detail=f"O produto pode ter até {MAX_PRODUCT_IMAGES} endereços de imagem válidos.")

    options = _json_value(payload.get("custom_options", (current or {}).get("custom_options", [])))
    if not isinstance(options, list) or len(options) > MAX_CUSTOM_OPTIONS:
        raise HTTPException(status_code=400, detail=f"O produto pode ter até {MAX_CUSTOM_OPTIONS} opções de personalização.")
    names: set[str] = set()
    for option in options:
        if not isinstance(option, dict):
            raise HTTPException(status_code=400, detail="Cada personalização precisa ser um objeto válido.")
        name = str(option.get("name") or "").strip()
        option_type = option.get("type", "text")
        if not name or len(name) > 80 or name.casefold() in names or option_type not in OPTION_TYPES:
            raise HTTPException(status_code=400, detail="Revise os nomes e tipos das personalizações do produto.")
        names.add(name.casefold())
        if option_type == "select":
            values = option.get("options")
            if not isinstance(values, list) or not values or any(not isinstance(value, str) or not value.strip() for value in values):
                raise HTTPException(status_code=400, detail=f"A personalização {name} precisa ter opções válidas.")
            normalized = [value.strip().casefold() for value in values]
            if len(normalized) != len(set(normalized)):
                raise HTTPException(status_code=400, detail=f"A personalização {name} não pode repetir opções.")


def validate_order_update(previous: dict, changes: dict) -> None:
    old_status = previous["status"]
    new_status = changes.get("status", old_status)
    if new_status not in ORDER_STATUS_TRANSITIONS.get(old_status, set()):
        raise HTTPException(status_code=400, detail="Esta mudança de andamento não é permitida.")

    old_payment = previous["payment_status"]
    new_payment = changes.get("payment_status", old_payment)
    if new_payment not in PAYMENT_STATUS_TRANSITIONS.get(old_payment, set()):
        raise HTTPException(status_code=400, detail="Esta mudança de pagamento não é permitida.")
    if old_status == "aguardando_pagamento" and new_status not in {"aguardando_pagamento", "cancelado"} and new_payment != "pago":
        raise HTTPException(status_code=400, detail="O pedido só pode ser recebido depois que o Pix for confirmado.")
def normalize_setting_methods(key: str, value: dict) -> dict:
    if key not in {"payments", "shipping"} or not isinstance(value.get("methods"), list):
        return value

    def normalized_name(method: Any) -> str:
        name = method if isinstance(method, str) else method.get("name", "") if isinstance(method, dict) else ""
        return unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode("ascii").strip().casefold()

    def is_delivery(method: Any) -> bool:
        name = normalized_name(method)
        return name.startswith(("entrega", "retirada", "busca na loja"))

    def is_payment(method: Any) -> bool:
        name = normalized_name(method)
        return name.startswith(("pix", "cartao", "dinheiro"))

    methods = value["methods"]
    filtered = [method for method in methods if not (is_delivery(method) if key == "payments" else is_payment(method))]
    if not filtered:
        filtered = ["Pix", "Cartão", "Dinheiro"] if key == "payments" else ["A combinar"]
    return {**value, "methods": filtered}


def validate_setting(key: str, value: dict) -> None:
    if key in {"payments", "shipping"}:
        methods = value.get("methods")
        if not isinstance(methods, list) or not methods:
            raise HTTPException(status_code=400, detail="Cadastre pelo menos uma opção disponível.")
        names = []
        for method in methods:
            name = method if isinstance(method, str) else method.get("name") if isinstance(method, dict) else None
            name = str(name or "").strip()
            if not name or len(name) > 120:
                raise HTTPException(status_code=400, detail="Cada opção precisa ter um nome de até 120 caracteres.")
            names.append(unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode("ascii").casefold())
        if len(names) != len(set(names)):
            raise HTTPException(status_code=400, detail="Remova as opções de pagamento ou entrega duplicadas.")
    if key == "payments":
        pix_key = value.get("pixKey", "")
        if not isinstance(pix_key, str) or len(pix_key.strip()) > 77 or (pix_key.strip() and (not pix_key.strip().isascii() or any(not char.isprintable() or char.isspace() for char in pix_key.strip()))):
            raise HTTPException(status_code=400, detail="A chave Pix deve ter até 77 caracteres ASCII, sem espaços.")
        for field, maximum, label in (("pixReceiverName", 25, "nome do recebedor"), ("pixCity", 15, "cidade da conta Pix")):
            text = value.get(field, "")
            if not isinstance(text, str):
                raise HTTPException(status_code=400, detail=f"Confira o {label}.")
            if text.strip():
                normalized = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
                normalized = re.sub(r"[^A-Za-z0-9 ]", "", normalized).strip()
                if not normalized or len(normalized) > maximum:
                    raise HTTPException(status_code=400, detail=f"O {label} deve ter até {maximum} caracteres simples.")
        _validate_image_address(value.get("pixQrImage"), "QR Code Pix")
    if key == "shipping":
        origin_zip = value.get("originZip", "")
        if not isinstance(origin_zip, str):
            raise HTTPException(status_code=400, detail="Informe um CEP de origem válido para calcular o frete.")
        digits = re.sub(r"\D", "", origin_zip)
        if digits and len(digits) != 8:
            raise HTTPException(status_code=400, detail="O CEP de origem precisa ter 8 números.")
    if key == "header_menu":
        items = value.get("items", [])
        if not isinstance(items, list) or len(items) > 20:
            raise HTTPException(status_code=400, detail="O menu pode ter até 20 itens.")
        for item in items:
            if not isinstance(item, dict):
                raise HTTPException(status_code=400, detail="Confira os itens do menu.")
            label = str(item.get("label") or "").strip()
            url = str(item.get("url") or "").strip()
            if not label or len(label) > 60 or not _is_safe_link(url):
                raise HTTPException(status_code=400, detail="Cada item do menu precisa de um nome e um link permitido.")

    if key == "branding":
        for field in ("logo", "favicon"):
            _validate_image_address(value.get(field), field)


def validate_checkout_customer(name: str, email: str, phone: str, address: dict) -> None:
    if not name or len(name) > 160:
        raise HTTPException(status_code=400, detail="Informe um nome de até 160 caracteres.")
    if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise HTTPException(status_code=400, detail="Informe um e-mail válido.")
    if not phone or len(phone) > 40:
        raise HTTPException(status_code=400, detail="Informe um telefone de até 40 caracteres.")
    if not isinstance(address, dict):
        raise HTTPException(status_code=400, detail="Endereço inválido.")
    if not str(address.get("street") or "").strip() or not str(address.get("city") or "").strip():
        raise HTTPException(status_code=400, detail="Informe a rua e a cidade para a entrega.")
    limits = {"street": 160, "number": 30, "zip": 20, "neighborhood": 100, "city": 100, "state": 30, "complement": 120}
    for field, maximum in limits.items():
        item = address.get(field, "")
        if not isinstance(item, str) or len(item) > maximum:
            raise HTTPException(status_code=400, detail="Confira os campos do endereço.")


def validate_customer_record(payload: dict, creating: bool = False) -> None:
    if creating and ("name" not in payload or "email" not in payload):
        raise HTTPException(status_code=400, detail="Informe o nome e o e-mail do cliente.")
    if "name" in payload and (not isinstance(payload["name"], str) or not payload["name"].strip() or len(payload["name"].strip()) > 160):
        raise HTTPException(status_code=400, detail="O nome do cliente deve ter de 1 a 160 caracteres.")
    if "email" in payload:
        email = payload["email"]
        if not isinstance(email, str):
            raise HTTPException(status_code=400, detail="Informe um e-mail válido para o cliente.")
        email = email.strip().lower()
        if len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            raise HTTPException(status_code=400, detail="Informe um e-mail válido para o cliente.")
        payload["email"] = email
    if "phone" in payload and (not isinstance(payload["phone"], str) or len(payload["phone"]) > 40):
        raise HTTPException(status_code=400, detail="O telefone do cliente deve ter até 40 caracteres.")
    if "address" in payload and not isinstance(_json_value(payload["address"]), dict):
        raise HTTPException(status_code=400, detail="O endereço do cliente precisa ser um objeto válido.")


def validate_banner_payload(payload: dict, current: dict | None = None) -> None:
    start = _as_utc(payload.get("starts_at", (current or {}).get("starts_at")))
    end = _as_utc(payload.get("ends_at", (current or {}).get("ends_at")))
    if start is not None and end is not None and end <= start:
        raise HTTPException(status_code=400, detail="O fim da campanha precisa ser posterior ao início.")
    _validate_image_address(payload.get("image_url"), "imagem")


def validate_content_image(payload: dict) -> None:
    _validate_image_address(payload.get("image_url"), "imagem")


def _json_value(value: Any) -> Any:
    return getattr(value, "obj", value)


def _as_utc(value: Any) -> datetime | None:
    if value is None:
        return None
    if not isinstance(value, datetime):
        raise HTTPException(status_code=400, detail="A data da campanha é inválida.")
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _is_safe_link(url: str) -> bool:
    lowered = url.lower()
    if url.startswith("/") and not url.startswith("//"):
        return True
    if url.startswith("#"):
        return True
    return lowered.startswith(("https://", "http://", "mailto:", "tel:"))


def _validate_image_address(value: Any, label: str) -> None:
    if value in (None, ""):
        return
    if not isinstance(value, str) or len(value) > 2048:
        raise HTTPException(status_code=400, detail=f"O endereço da {label} é inválido ou muito longo.")
    value = value.strip()
    if value.startswith("/") and not value.startswith("//"):
        return
    parsed = urlsplit(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise HTTPException(status_code=400, detail=f"Informe um endereço direto de imagem HTTP/HTTPS ou envie um arquivo.")
