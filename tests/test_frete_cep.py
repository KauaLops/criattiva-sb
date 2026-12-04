"""Consulta de CEP do frete com a internet simulada: BrasilAPI, ViaCEP de reserva e centro da cidade."""
import io
import json
from urllib.error import HTTPError, URLError

import pytest

from app.services import shipping


@pytest.fixture
def web(monkeypatch):
    """Simula as APIs: cada URL responde com um dict/list (JSON), um código HTTP de erro (int) ou 'offline'."""
    monkeypatch.undo()  # tira o CEP falso do conftest para testar a consulta de verdade
    shipping.lookup_postal_code.cache_clear()
    shipping.city_coordinates.cache_clear()
    routes, calls = {}, []

    def fake_urlopen(request, timeout=5):
        url = request.full_url
        calls.append(url)
        for prefix, answer in routes.items():
            if url.startswith(prefix):
                if answer == "offline":
                    raise URLError("sem rede")
                if isinstance(answer, int):
                    raise HTTPError(url, answer, "erro", {}, None)
                return io.BytesIO(json.dumps(answer).encode())
        raise HTTPError(url, 404, "não achou", {}, None)

    monkeypatch.setattr(shipping, "urlopen", fake_urlopen)
    yield routes, calls
    shipping.lookup_postal_code.cache_clear()
    shipping.city_coordinates.cache_clear()


BRASILAPI = "https://brasilapi.com.br/api/cep/v2/"
VIACEP = "https://viacep.com.br/ws/"
AWESOME = "https://cep.awesomeapi.com.br/json/"
NOMINATIM = "https://nominatim.openstreetmap.org/search"


def _brasilapi(city, state, lat=None, lon=None):
    return {"city": city, "state": state, "location": {"type": "Point", "coordinates": {"latitude": lat, "longitude": lon} if lat else {}}}


def test_usa_a_brasilapi_quando_ela_acha(web):
    routes, _ = web
    routes[BRASILAPI + "58400000"] = _brasilapi("Campina Grande", "PB", "-7.23", "-35.88")
    assert shipping.lookup_postal_code("58400000") == {"city": "Campina Grande", "state": "PB", "coordinates": (-7.23, -35.88)}


def test_cep_geral_da_cidade_cai_no_viacep(web):
    routes, _ = web
    routes[BRASILAPI + "58580000"] = 404
    routes[VIACEP + "58580000"] = {"cep": "58580-000", "localidade": "Serra Branca", "uf": "PB"}
    assert shipping.lookup_postal_code("58580000") == {"city": "Serra Branca", "state": "PB", "coordinates": None}


def test_brasilapi_fora_do_ar_tambem_usa_o_viacep(web):
    routes, _ = web
    routes[BRASILAPI] = 500
    routes[VIACEP] = {"localidade": "Serra Branca", "uf": "PB"}
    assert shipping.lookup_postal_code("58580111")["city"] == "Serra Branca"


def test_cep_inexistente_nas_duas(web):
    routes, _ = web
    routes[VIACEP] = {"erro": True}
    with pytest.raises(shipping.ShippingCalculationError) as error:
        shipping.lookup_postal_code("99999999")
    assert error.value.status_code == 400 and "Não encontramos" in str(error.value)


def test_sem_internet_avisa_para_tentar_de_novo(web):
    routes, _ = web
    routes[BRASILAPI] = "offline"
    routes[AWESOME] = "offline"
    routes[VIACEP] = "offline"
    with pytest.raises(shipping.ShippingCalculationError) as error:
        shipping.lookup_postal_code("58580111")
    assert error.value.status_code == 503


def test_mesma_cidade_com_cep_geral_cobra_entrega_local(web):
    routes, _ = web
    routes[BRASILAPI] = 404
    routes[VIACEP] = {"localidade": "Serra Branca", "uf": "PB"}
    quote = shipping.calculate_shipping({"zip": "58580-000"}, {"originZip": "58580000"}, "Entrega a domicílio")
    assert quote["fee"] == shipping.Decimal("2.00") and quote["city"] == "Serra Branca"


def test_outra_cidade_sem_coordenadas_usa_o_centro_da_cidade(web):
    routes, calls = web
    routes[BRASILAPI] = 404
    routes[VIACEP + "58580000"] = {"localidade": "Serra Branca", "uf": "PB"}
    routes[VIACEP + "58400000"] = {"localidade": "Campina Grande", "uf": "PB"}
    routes[NOMINATIM + "?city=Serra+Branca"] = [{"lat": "-7.4828", "lon": "-36.6647"}]
    routes[NOMINATIM + "?city=Campina+Grande"] = [{"lat": "-7.2307", "lon": "-35.8811"}]
    quote = shipping.calculate_shipping({"zip": "58400000"}, {"originZip": "58580000"}, "Entrega a domicílio")
    assert quote["city"] == "Campina Grande" and quote["distance_km"] > 100 and quote["fee"] > shipping.Decimal("8.00")


def test_cep_da_loja_errado_avisa_que_e_o_cep_de_origem(web):
    routes, _ = web
    routes[VIACEP + "58580000"] = {"erro": True}
    routes[BRASILAPI + "58400000"] = _brasilapi("Campina Grande", "PB", "-7.23", "-35.88")
    with pytest.raises(shipping.ShippingCalculationError) as error:
        shipping.calculate_shipping({"zip": "58400000"}, {"originZip": "58580000"}, "Entrega a domicílio")
    assert "CEP de origem da loja" in str(error.value)


@pytest.mark.parametrize("destination", ["58580-000", "58580111"])
def test_cep_da_cidade_da_loja_funciona_mesmo_sem_internet(web, destination):
    routes, _ = web
    routes[BRASILAPI] = "offline"
    routes[VIACEP] = "offline"
    quote = shipping.calculate_shipping({"zip": destination}, {"originZip": "58580-000"}, "Entrega a domicílio")
    assert quote["fee"] == shipping.Decimal("2.00") and quote["message"] == "Entrega na mesma cidade."


def test_awesomeapi_entra_quando_a_brasilapi_falha_e_traz_coordenadas(web):
    routes, calls = web
    routes[BRASILAPI] = 404  # a BrasilAPI responde 404 também quando os serviços dela caem
    routes[AWESOME + "58400000"] = {"city": "Campina Grande", "state": "PB", "lat": "-7.2307", "lng": "-35.8811"}
    assert shipping.lookup_postal_code("58400000") == {"city": "Campina Grande", "state": "PB", "coordinates": (-7.2307, -35.8811)}
    assert not any(url.startswith(VIACEP) for url in calls)


def test_falhas_ficam_registradas_no_log(web, monkeypatch):
    routes, _ = web
    routes[BRASILAPI] = "offline"
    routes[AWESOME] = 404
    routes[VIACEP] = {"localidade": "Campina Grande", "uf": "PB"}
    logged = []
    monkeypatch.setattr(shipping.LOG, "warning", lambda message, *args: logged.append(message % args))
    assert shipping.lookup_postal_code("58400000")["city"] == "Campina Grande"
    assert any("BrasilAPI" in line for line in logged) and any("AwesomeAPI" in line for line in logged)
