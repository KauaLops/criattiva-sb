"""Nomes de pagamento e entrega usados pelo painel e pelo checkout."""
import unicodedata

DEFAULT_PAYMENTS = ("Pix", "Cartão", "Dinheiro")
DELIVERY_PREFIXES = ("entrega", "retirada", "busca na loja")
PAYMENT_PREFIXES = ("pix", "cartao", "dinheiro")


def normalize_method_name(name: object) -> str:
    text = unicodedata.normalize("NFKD", str(name or ""))
    return text.encode("ascii", "ignore").decode("ascii").strip().casefold()
