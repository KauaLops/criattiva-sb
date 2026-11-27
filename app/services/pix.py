import base64
import re
import unicodedata
from decimal import Decimal
from io import BytesIO

PIX_RECEIVING_KEY = "66602710000108"
DEFAULT_PIX_RECEIVER_NAME = "VITOR DA SILVA NEVES"
DEFAULT_PIX_CITY = "SERRA BRANCA"


class PixConfigurationError(ValueError):
    pass


def _tlv(tag: str, value: str) -> str:
    if len(value) > 99:
        raise PixConfigurationError("Um dos dados do Pix excede o tamanho permitido.")
    return f"{tag}{len(value):02d}{value}"


def _emv_text(value: str, label: str, max_length: int) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    normalized = re.sub(r"[^A-Za-z0-9 ]", "", normalized).upper()
    normalized = " ".join(normalized.split())
    if not normalized or len(normalized) > max_length:
        raise PixConfigurationError(f"Confira {label}: use de 1 a {max_length} caracteres simples.")
    return normalized


def build_pix_payload(key: str, receiver_name: str, city: str, amount: Decimal, txid: str) -> str:
    key = str(key or "").strip()
    if not key or len(key) > 77 or not key.isascii() or any(not character.isprintable() or character.isspace() for character in key):
        raise PixConfigurationError("Cadastre uma chave Pix válida da loja nas configurações de pagamento.")

    amount = Decimal(str(amount)).quantize(Decimal("0.01"))
    if amount <= 0:
        raise PixConfigurationError("O valor do pedido não é válido para gerar o Pix.")

    receiver = _emv_text(str(receiver_name or ""), "o nome do recebedor", 25)
    merchant_city = _emv_text(str(city or ""), "a cidade da conta Pix", 15)
    reference = re.sub(r"[^A-Za-z0-9]", "", str(txid or ""))[:25] or "***"

    merchant_account = _tlv("00", "br.gov.bcb.pix") + _tlv("01", key)
    additional_data = _tlv("05", reference)
    payload = "".join((
        _tlv("00", "01"),
        _tlv("26", merchant_account),
        _tlv("52", "0000"),
        _tlv("53", "986"),
        _tlv("54", f"{amount:.2f}"),
        _tlv("58", "BR"),
        _tlv("59", receiver),
        _tlv("60", merchant_city),
        _tlv("62", additional_data),
    ))
    crc_input = f"{payload}6304"
    crc = 0xFFFF
    for byte in crc_input.encode("ascii"):
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return f"{crc_input}{crc:04X}"


def pix_qr_data_url(payload: str) -> str:
    try:
        import qrcode
        from qrcode.image.svg import SvgPathImage
    except ImportError as error:
        raise RuntimeError("Instale as dependências do projeto para gerar o QR Code Pix.") from error

    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=8, border=4)
    code.add_data(payload)
    code.make(fit=True)
    image = code.make_image(image_factory=SvgPathImage)
    with BytesIO() as stream:
        image.save(stream)
        encoded = base64.b64encode(stream.getvalue()).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"
