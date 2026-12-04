"""DTO do pagamento com cartão: o que o formulário do Mercado Pago envia depois de gerar o token.

Nenhum dado do cartão (número, validade, código de segurança) passa por aqui: só o token de uso único.
"""
import re
from dataclasses import dataclass

from ..core.constants import EMAIL_RE
from ..core.errors import DomainError

TOKEN_RE = re.compile(r"[A-Za-z0-9-]{8,64}")
METHOD_RE = re.compile(r"[a-z_]{2,30}")
DOCUMENT_TYPES = {"CPF", "CNPJ"}
MAX_INSTALLMENTS = 12


@dataclass(frozen=True)
class CardPaymentRequest:
    token: str
    payment_method_id: str
    issuer_id: str | None
    installments: int
    payer_email: str
    document_type: str
    document_number: str

    @classmethod
    def from_payload(cls, body: dict) -> "CardPaymentRequest":
        if not isinstance(body, dict):
            raise DomainError("Dados do cartão inválidos.")
        token = str(body.get("token") or "").strip()
        method = str(body.get("payment_method_id") or "").strip()
        issuer = body.get("issuer_id")
        issuer = str(issuer).strip() if issuer not in (None, "") else None
        installments = body.get("installments")
        payer = body.get("payer") if isinstance(body.get("payer"), dict) else {}
        identification = payer.get("identification") if isinstance(payer.get("identification"), dict) else {}
        email = str(payer.get("email") or "").strip().lower()
        document_type = str(identification.get("type") or "").strip().upper()
        document_number = re.sub(r"\D", "", str(identification.get("number") or ""))
        if not TOKEN_RE.fullmatch(token) or not METHOD_RE.fullmatch(method):
            raise DomainError("Confira os dados do cartão e tente novamente.")
        if issuer is not None and not issuer.isdigit():
            raise DomainError("Confira os dados do cartão e tente novamente.")
        if isinstance(installments, bool) or not isinstance(installments, (int, str)) or not str(installments).isdigit():
            raise DomainError("Escolha o número de parcelas.")
        installments = int(installments)
        if not 1 <= installments <= MAX_INSTALLMENTS:
            raise DomainError("Escolha o número de parcelas.")
        if not EMAIL_RE.fullmatch(email) or len(email) > 254:
            raise DomainError("Informe um e-mail válido para o pagamento.")
        if document_type not in DOCUMENT_TYPES or len(document_number) not in (11, 14):
            raise DomainError("Informe o CPF ou CNPJ do titular do cartão.")
        return cls(token, method, issuer, installments, email, document_type, document_number)
