import json
import math
import re
import unicodedata
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from ..core.errors import DomainError


class ShippingCalculationError(DomainError, ValueError):
    """Erro de frete com mensagem para o cliente; vira resposta HTTP pelo tratador global de DomainError."""


DEFAULT_ORIGIN_ZIP = "58580000"


def is_pickup_method(method: object) -> bool:
    method_normalized = _normalize_place(str(method or ""))
    return method_normalized.startswith(("retirada", "retirar", "buscar na loja", "busca na loja", "pickup"))


def available_shipping_methods(shipping_config: dict) -> list[str]:
    configured = (shipping_config or {}).get("methods", [])
    methods = []
    if isinstance(configured, list):
        for item in configured:
            name = item if isinstance(item, str) else item.get("name") if isinstance(item, dict) else ""
            if isinstance(name, str) and name.strip():
                methods.append(name.strip())
    if not methods:
        return ["Entrega a domicílio", "Busca na Loja"]
    if len(methods) == 1 and _normalize_place(methods[0]) == "a combinar":
        return ["Entrega a domicílio", "Busca na Loja"]
    methods = ["Entrega a domicílio" if _normalize_place(method) == "a combinar" else method for method in methods]
    if not any(not is_pickup_method(method) for method in methods):
        return ["Entrega a domicílio", *methods]
    return methods


def normalize_postal_code(value: object) -> str:
    postal_code = re.sub(r"\D", "", str(value or ""))
    if len(postal_code) != 8:
        raise ShippingCalculationError("Informe um CEP válido com 8 números.")
    return postal_code


@lru_cache(maxsize=512)
def lookup_postal_code(postal_code: str) -> dict:
    request = Request(
        f"https://brasilapi.com.br/api/cep/v2/{postal_code}",
        headers={"User-Agent": "Criattiva.sb/1.0 (shipping estimate)"},
    )
    try:
        with urlopen(request, timeout=5) as response:
            data = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        if error.code in (400, 404):
            raise ShippingCalculationError("Não encontramos esse CEP. Confira o endereço e tente novamente.") from error
        raise ShippingCalculationError("Não foi possível consultar o CEP agora. Tente novamente em instantes.", 503) from error
    except (URLError, TimeoutError, OSError, json.JSONDecodeError) as error:
        raise ShippingCalculationError("Não foi possível consultar o CEP agora. Tente novamente em instantes.", 503) from error

    if not isinstance(data, dict):
        raise ShippingCalculationError("A consulta do CEP retornou uma resposta inválida.", 503)
    location = data.get("location")
    coordinates = location.get("coordinates") if isinstance(location, dict) else None
    coordinates = coordinates if isinstance(coordinates, dict) else {}
    try:
        latitude = float(coordinates.get("latitude"))
        longitude = float(coordinates.get("longitude"))
        if not (math.isfinite(latitude) and math.isfinite(longitude)):
            raise ValueError
        point = (latitude, longitude)
    except (TypeError, ValueError):
        point = None
    return {
        "city": str(data.get("city") or "").strip(),
        "state": str(data.get("state") or "").strip().upper(),
        "coordinates": point,
    }


def _normalize_place(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode("ascii")
    return " ".join(normalized.casefold().split())


def _distance_km(origin: tuple[float, float], destination: tuple[float, float]) -> float:
    earth_radius_km = 6371.0088
    lat1, lon1 = map(math.radians, origin)
    lat2, lon2 = map(math.radians, destination)
    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1
    haversine = math.sin(delta_lat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(delta_lon / 2) ** 2
    return earth_radius_km * 2 * math.asin(math.sqrt(min(1, haversine)))


def calculate_shipping(address: dict, shipping_config: dict, method: str) -> dict:
    if is_pickup_method(method):
        return {"fee": Decimal("0.00"), "distance_km": None, "city": "", "state": "", "message": "Busca na loja sem frete."}

    configured_origin = str((shipping_config or {}).get("originZip") or DEFAULT_ORIGIN_ZIP).strip()
    origin_zip = normalize_postal_code(configured_origin)
    destination_zip = normalize_postal_code((address or {}).get("zip"))
    origin = lookup_postal_code(origin_zip)
    destination = lookup_postal_code(destination_zip)
    if not origin["city"] or not origin["state"] or not destination["city"] or not destination["state"]:
        raise ShippingCalculationError("Não foi possível identificar a cidade de um dos CEPs. Confira os CEPs e tente novamente.")

    same_city = (
        _normalize_place(origin["city"]) == _normalize_place(destination["city"])
        and origin["state"] == destination["state"]
    )
    if same_city:
        return {
            "fee": Decimal("2.00"),
            "distance_km": None,
            "city": destination["city"],
            "state": destination["state"],
            "message": "Entrega na mesma cidade.",
        }

    if not origin["coordinates"] or not destination["coordinates"]:
        raise ShippingCalculationError("Não encontramos a localização de um dos CEPs para estimar a distância. Entre em contato para combinar a entrega.")

    straight_line_km = _distance_km(origin["coordinates"], destination["coordinates"])
    estimated_road_km = straight_line_km * 1.25
    extra_km = max(Decimal("0.00"), Decimal(str(estimated_road_km)) - Decimal("40.00"))
    fee = Decimal("8.00") + extra_km * Decimal("0.50")
    fee = fee.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    distance = Decimal(str(estimated_road_km)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return {
        "fee": fee,
        "distance_km": distance,
        "city": destination["city"],
        "state": destination["state"],
        "message": "Frete estimado pela distância entre os CEPs.",
    }
