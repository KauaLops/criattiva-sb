"""Página Sobre Nós: rota /sobre com SEO, conteúdo editável no painel, indicadores reais e depoimentos aprovados."""

import json
import re
from datetime import date

import pytest
from psycopg.types.json import Jsonb


@pytest.fixture(autouse=True)
def clean_about(request):
    yield
    if "database" not in request.fixturenames:
        return
    import psycopg

    from tests.conftest import TEST_DATABASE_URL

    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as connection:
        connection.execute("DELETE FROM store_settings WHERE setting_key='about'")


def _admin(make_admin, login, role="principal"):
    email, password = make_admin(email=f"{role}@criattiva.test", role=role)
    return login(email, password)


def _publish(client, csrf, value):
    return client.put("/api/v1/admin/about", json={"value": value}, headers={"x-csrf-token": csrf})


def _order(db, number, status="concluido", payment_status="pago", email="cliente@exemplo.com", quantity=2):
    db.execute(
        """INSERT INTO orders(order_number,customer_name,customer_email,total,items,delivery,status,payment_method,payment_status)
           VALUES(%s,'Cliente',%s,50,%s,%s,%s,'Pix',%s)""",
        (number, email, Jsonb([{"id": "x", "title": "Caneca", "quantity": quantity}]), Jsonb({}), status, payment_status),
    )


def test_rota_sobre_tem_seo_e_dados_estruturados(client, db):
    response = client.get("/sobre")
    assert response.status_code == 200
    html = response.text
    assert "<title>Sobre Nós · Criattiva.sb</title>" in html
    assert 'property="og:type"' in html and 'property="og:url"' in html and "/sobre" in html
    assert '<link rel="canonical"' in html
    data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1))
    assert data["@type"] == "AboutPage"
    assert data["mainEntity"]["@type"] == "Organization"
    assert "/js/store/about.js" in html


def test_conteudo_padrao_esconde_o_que_falta(client, db):
    body = client.get("/api/v1/public/about").json()
    about = body["about"]
    assert about["hero"]["title"] == "Transformamos ideias em momentos especiais."
    assert about["cta"]["title"] == "Vamos criar algo especial juntos?"
    assert len(about["differentials"]["items"]) == 6
    assert len(about["process"]["steps"]) == 5
    # Nada inventado: sem linha do tempo, equipe, fotos ou números até a loja cadastrar.
    assert about["story"]["timeline"] == [] and about["team"]["members"] == [] and about["gallery"]["images"] == []
    assert body["metrics"] == []
    assert body["reviews"] == []
    assert "metrics" not in about["numbers"]


def test_home_nao_traz_mais_o_sobre(client, db):
    db.execute(
        "INSERT INTO store_settings(setting_key,value) VALUES('about',%s) ON CONFLICT(setting_key) DO UPDATE SET value=EXCLUDED.value",
        (Jsonb({"hero": {"title": "Oi"}}),),
    )
    assert "about" not in client.get("/api/v1/public/home").json()["settings"]


def test_indicadores_vem_dos_pedidos_reais(client, db):
    _order(db, "CR-1", email="a@exemplo.com", quantity=3)
    _order(db, "CR-2", status="recebido", email="b@exemplo.com", quantity=1)
    _order(db, "CR-3", status="cancelado", email="c@exemplo.com", quantity=9)
    _order(db, "CR-4", status="recebido", payment_status="pendente", email="d@exemplo.com", quantity=9)
    metrics = {item["key"]: item for item in client.get("/api/v1/public/about").json()["metrics"]}
    assert metrics["customers"]["value"] == 2
    assert metrics["products"]["value"] == 4
    assert metrics["orders"]["value"] == 1
    assert "years" not in metrics and "rating" not in metrics


def test_avaliacoes_aprovadas_e_media(client, db, make_customer):
    csrf = make_customer(email="ana@exemplo.com", name="Ana Paula Souza")
    client.post("/api/v1/public/reviews", json={"rating": 4, "comment": "Ficou lindo demais!"}, headers={"x-csrf-token": csrf})
    assert client.get("/api/v1/public/about").json()["reviews"] == []

    db.execute("UPDATE reviews SET approved=true")
    body = client.get("/api/v1/public/about").json()
    assert [(item["customer_name"], item["comment"]) for item in body["reviews"]] == [("Ana S.", "Ficou lindo demais!")]
    rating = next(item for item in body["metrics"] if item["key"] == "rating")
    assert rating["value"] == 4.0 and rating["suffix"] == "/5" and rating["detail"] == "em 1 avaliação"


def test_painel_publica_e_a_loja_mostra(client, db, make_admin, login):
    csrf = _admin(make_admin, login)
    current = client.get("/api/v1/admin/about").json()
    assert current["sectionNames"]["story"] == "Nossa história"
    content = current["content"]
    content["story"]["timeline"] = [
        {"year": "2022", "title": "Primeiros pedidos", "text": "As primeiras canecas saíram do ateliê.", "image": ""},
        {"year": "", "title": "Sem ano", "text": "", "image": ""},
    ]
    content["team"]["members"] = [{"name": "Fundadora", "role": "Criação", "bio": "", "photo": ""}, {"name": "", "role": "", "bio": "", "photo": ""}]
    content["numbers"]["foundedYear"] = date.today().year - 3
    content["numbers"]["metrics"]["customers"] = {"enabled": True, "label": "clientes felizes", "mode": "manual", "value": 120}
    content["sections"]["gallery"]["enabled"] = False
    content["sectionOrder"] = ["cta"] + [key for key in content["sectionOrder"] if key != "cta"]
    response = _publish(client, csrf, content)
    assert response.status_code == 200, response.text

    body = client.get("/api/v1/public/about").json()
    about = body["about"]
    assert [item["year"] for item in about["story"]["timeline"]] == ["2022"]
    assert [member["name"] for member in about["team"]["members"]] == ["Fundadora"]
    assert about["sections"]["gallery"]["enabled"] is False
    assert about["sectionOrder"][0] == "cta"
    metrics = {item["key"]: item for item in body["metrics"]}
    assert metrics["customers"] == {"key": "customers", "label": "clientes felizes", "value": 120, "decimals": 0}
    assert metrics["years"]["value"] == 3
    assert db.execute("SELECT count(*) AS total FROM audit_logs WHERE entity_id='about'").fetchone()["total"] == 1


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda c: c["cta"].update(primaryUrl="javascript:alert(1)"), "link"),
        (lambda c: c["hero"].update(title="x" * 301), "até 300"),
        (lambda c: c["numbers"].update(foundedYear=date.today().year + 1), "ano de início"),
        (lambda c: c["numbers"]["metrics"]["orders"].update(mode="manual", value=-5), "entre 0"),
        (lambda c: c["testimonials"].update(limit=100), "3 a 30"),
        (lambda c: c.update(sectionOrder=["hero", "inexistente"]), "ordem"),
        (lambda c: c["story"].update(timeline=[{"year": "2020", "title": "x"}] * 31), "até 30"),
    ],
)
def test_painel_valida_o_conteudo(client, db, make_admin, login, change, message):
    csrf = _admin(make_admin, login)
    content = client.get("/api/v1/admin/about").json()["content"]
    change(content)
    response = _publish(client, csrf, content)
    assert response.status_code == 400
    assert message in response.json()["error"]


def test_permissoes_do_painel(client, db, make_admin, login):
    assert client.get("/api/v1/admin/about").status_code == 401
    csrf = _admin(make_admin, login, role="vendas")
    assert client.get("/api/v1/admin/about").status_code == 403
    assert _publish(client, csrf, {}).status_code == 403
    client.cookies.clear()
    csrf = _admin(make_admin, login, role="conteudo")
    assert client.get("/api/v1/admin/about").status_code == 200
    assert _publish(client, csrf, {}).status_code == 200


def test_conteudo_invalido_salvo_volta_ao_padrao(client, db):
    db.execute(
        "INSERT INTO store_settings(setting_key,value) VALUES('about',%s) ON CONFLICT(setting_key) DO UPDATE SET value=EXCLUDED.value",
        (Jsonb({"testimonials": {"limit": "muitos"}}),),
    )
    assert client.get("/api/v1/public/about").json()["about"]["hero"]["title"] == "Transformamos ideias em momentos especiais."
