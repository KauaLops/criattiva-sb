import http.client
import json
import logging
import math
import re
import unicodedata
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from ..core.errors import DomainError


class ShippingCalculationError(DomainError, ValueError):
    """Erro de frete com mensagem para o cliente; vira resposta HTTP pelo tratador global de DomainError."""


SERRA_BRANCA_ZIP = "58580000"
DEFAULT_ORIGIN_ZIP = SERRA_BRANCA_ZIP
LOG = logging.getLogger("criattiva.shipping")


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


USER_AGENT = "Criattiva.sb/1.0 (calculo de frete)"
UNAVAILABLE_MESSAGE = "Não foi possível consultar o CEP agora. Tente novamente em instantes."


class _NotFound(Exception):
    pass


def _get_json(url: str, timeout: float = 2.5):
    """GET em JSON. 400/404 viram _NotFound; falhas de rede e respostas estranhas, OSError."""
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        if error.code in (400, 404):
            raise _NotFound from error
        raise OSError(f"HTTP {error.code}") from error
    except (URLError, TimeoutError, http.client.HTTPException, json.JSONDecodeError, UnicodeDecodeError) as error:
        raise OSError(str(error) or error.__class__.__name__) from error


def _point(latitude, longitude):
    try:
        point = (float(latitude), float(longitude))
    except (TypeError, ValueError):
        return None
    return point if all(math.isfinite(value) for value in point) and point != (0.0, 0.0) else None


def _from_brasilapi(postal_code: str) -> dict:
    data = _get_json(f"https://brasilapi.com.br/api/cep/v2/{postal_code}")
    if not isinstance(data, dict):
        raise OSError("resposta inválida da BrasilAPI")
    location = data.get("location")
    coordinates = location.get("coordinates") if isinstance(location, dict) else None
    coordinates = coordinates if isinstance(coordinates, dict) else {}
    return {
        "city": str(data.get("city") or "").strip(),
        "state": str(data.get("state") or "").strip().upper(),
        "coordinates": _point(coordinates.get("latitude"), coordinates.get("longitude")),
    }


def _from_awesomeapi(postal_code: str) -> dict:
    data = _get_json(f"https://cep.awesomeapi.com.br/json/{postal_code}")
    if not isinstance(data, dict):
        raise OSError("resposta inválida da AwesomeAPI")
    return {
        "city": str(data.get("city") or "").strip(),
        "state": str(data.get("state") or "").strip().upper(),
        "coordinates": _point(data.get("lat"), data.get("lng")),
    }


def _from_viacep(postal_code: str) -> dict:
    # O ViaCEP conhece os CEPs gerais de cidade (como 58580-000) que a BrasilAPI às vezes não acha. Não traz coordenadas.
    data = _get_json(f"https://viacep.com.br/ws/{postal_code}/json/")
    if not isinstance(data, dict):
        raise OSError("resposta inválida do ViaCEP")
    if data.get("erro"):
        raise _NotFound
    return {"city": str(data.get("localidade") or "").strip(), "state": str(data.get("uf") or "").strip().upper(), "coordinates": None}


@lru_cache(maxsize=512)
def city_coordinates(city: str, state: str):
    """Centro aproximado da cidade (OpenStreetMap), usado quando o CEP não traz a localização."""
    query = urlencode({"city": city, "state": state, "country": "Brasil", "format": "json", "limit": 1})
    try:
        results = _get_json(f"https://nominatim.openstreetmap.org/search?{query}")
    except (_NotFound, OSError):
        return None
    if isinstance(results, list) and results and isinstance(results[0], dict):
        return _point(results[0].get("lat"), results[0].get("lon"))
    return None


@lru_cache(maxsize=512)
def lookup_postal_code(postal_code: str) -> dict:
    """Cidade, UF e coordenadas do CEP. Tenta BrasilAPI, AwesomeAPI e ViaCEP, nessa ordem, até uma responder.

    A BrasilAPI devolve 404 tanto para CEP inexistente quanto quando os serviços dela estão fora do ar,
    então um 404 dela sozinho não basta para dizer ao cliente que o CEP não existe.
    """
    not_found = 0
    sources = (("BrasilAPI", _from_brasilapi), ("AwesomeAPI", _from_awesomeapi), ("ViaCEP", _from_viacep))
    for name, source in sources:
        try:
            found = source(postal_code)
        except _NotFound:
            not_found += 1
            LOG.warning("CEP %s não encontrado na %s", postal_code, name)
            continue
        except OSError as error:
            LOG.warning("Falha ao consultar o CEP %s na %s: %s", postal_code, name, error)
            continue
        if found["city"] and found["state"]:
            return found
        LOG.warning("A %s não trouxe cidade e UF para o CEP %s", name, postal_code)
    if not_found == len(sources):
        raise ShippingCalculationError(f"Não encontramos o CEP {postal_code[:5]}-{postal_code[5:]}. Confira o endereço e tente novamente.")
    raise ShippingCalculationError(UNAVAILABLE_MESSAGE, 503)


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


def _local_delivery(city: str, state: str) -> dict:
    return {
        "fee": Decimal("2.00"),
        "distance_km": None,
        "city": city,
        "state": state,
        "message": "Entrega na mesma cidade.",
    }


def calculate_shipping(address: dict, shipping_config: dict, method: str) -> dict:
    if is_pickup_method(method):
        return {"fee": Decimal("0.00"), "distance_km": None, "city": "", "state": "", "message": "Busca na loja sem frete."}

    configured_origin = str((shipping_config or {}).get("originZip") or DEFAULT_ORIGIN_ZIP).strip()
    origin_zip = normalize_postal_code(configured_origin)
    destination_zip = normalize_postal_code((address or {}).get("zip"))
    # O CEP geral da loja já identifica o município, mesmo sem acesso aos provedores.
    if destination_zip == origin_zip == SERRA_BRANCA_ZIP:
        return _local_delivery("Serra Branca", "PB")
    if destination_zip[:5] == origin_zip[:5]:
        try:
            place = lookup_postal_code(destination_zip)
        except ShippingCalculationError as error:
            if destination_zip != origin_zip and error.status_code != 503:
                raise
            # Só o prefixo não basta para substituir a cidade informada pelo cliente.
            return _local_delivery("", "")
        return _local_delivery(place["city"], place["state"])
    try:
        origin = lookup_postal_code(origin_zip)
    except ShippingCalculationError as error:
        if error.status_code == 503:
            raise
        raise ShippingCalculationError(
            "O CEP de origem da loja não foi encontrado. Confira o campo “CEP de origem da loja” em Informações de entrega, no painel.", 503
        ) from error
    destination = lookup_postal_code(destination_zip)
    if not origin["city"] or not origin["state"] or not destination["city"] or not destination["state"]:
        raise ShippingCalculationError("Não foi possível identificar a cidade de um dos CEPs. Confira os CEPs e tente novamente.")

    same_city = (
        _normalize_place(origin["city"]) == _normalize_place(destination["city"])
        and origin["state"] == destination["state"]
    )
    if same_city:
        return _local_delivery(destination["city"], destination["state"])

    origin_point = origin["coordinates"] or city_coordinates(origin["city"], origin["state"])
    destination_point = destination["coordinates"] or city_coordinates(destination["city"], destination["state"])
    if not origin_point or not destination_point:
        raise ShippingCalculationError("Não encontramos a localização de um dos CEPs para estimar a distância. Entre em contato para combinar a entrega.")

    straight_line_km = _distance_km(origin_point, destination_point)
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
