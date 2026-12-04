"""Avaliações de produto no estilo marketplace: etiquetas, fotos, variação comprada e votos de "Útil"."""

import pytest
from psycopg.types.json import Jsonb

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 200
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 200


@pytest.fixture(autouse=True)
def review_photos_dir(tmp_path, monkeypatch):
    from app.services import review_details

    monkeypatch.setattr(review_details, "REVIEW_UPLOAD_DIR", tmp_path / "reviews")
    return tmp_path / "reviews"


def _slug(db, product_id):
    return db.execute("SELECT slug FROM products WHERE id=%s", (product_id,)).fetchone()["slug"]


def _upload(client, csrf, content=JPEG, content_type="image/jpeg"):
    return client.post("/api/v1/public/reviews/photos", files={"image": ("foto.jpg", content, content_type)}, headers={"x-csrf-token": csrf})


def _review(client, csrf, product_id, **extra):
    payload = {"rating": 5, "comment": "Ficou linda, amei!", "product_id": product_id, **extra}
    return client.post("/api/v1/public/reviews", json=payload, headers={"x-csrf-token": csrf})


def _product_page(client, db, product_id):
    return client.get(f"/api/v1/public/products/{_slug(db, product_id)}").json()


def test_avaliacao_com_etiquetas_e_fotos(client, db, make_customer, make_product, review_photos_dir):
    product_id = make_product()
    csrf = make_customer()
    upload = _upload(client, csrf)
    assert upload.status_code == 201
    url = upload.json()["url"]
    assert url.startswith("/uploads/reviews/") and url.endswith(".jpg")
    assert (review_photos_dir / url.rsplit("/", 1)[1]).read_bytes() == JPEG

    response = _review(client, csrf, product_id, tags=["Ótimo acabamento", "Bem embalado"], photos=[url])
    assert response.status_code == 201, response.text
    assert _product_page(client, db, product_id)["reviews"] == []  # em moderação

    db.execute("UPDATE reviews SET approved=true")
    data = _product_page(client, db, product_id)
    review = data["reviews"][0]
    assert review["tags"] == ["Ótimo acabamento", "Bem embalado"]
    assert review["photos"] == [url]
    assert review["helpful"] == 0 and review["id"]
    assert data["reviewSummary"]["tags"] == [{"tag": "Ótimo acabamento", "count": 1}, {"tag": "Bem embalado", "count": 1}]
    assert data["reviewSummary"]["withPhotos"] == 1
    assert "Ótimo acabamento" in data["reviewOptions"]["tags"] and data["reviewOptions"]["maxPhotos"] == 3


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        ({"tags": ["Inventada"]}, "etiquetas da lista"),
        ({"tags": ["Ótimo acabamento", "Igual à foto", "Cores bonitas", "Bem embalado", "Chegou rápido", "Vale o preço"]}, "até 5"),
        ({"tags": "Ótimo acabamento"}, "etiquetas"),
        ({"photos": ["https://exemplo.com/foto.jpg"]}, "não foi encontrada"),
        ({"photos": ["/uploads/reviews/00000000-0000-0000-0000-000000000000.jpg"]}, "não foi encontrada"),
        ({"photos": ["/uploads/reviews/../../app/main.py"]}, "não foi encontrada"),
    ],
)
def test_etiquetas_e_fotos_invalidas(client, db, make_customer, make_product, extra, message):
    product_id = make_product()
    response = _review(client, make_customer(), product_id, **extra)
    assert response.status_code == 400
    assert message in response.json()["error"]


def test_no_maximo_tres_fotos(client, db, make_customer, make_product):
    product_id = make_product()
    csrf = make_customer()
    urls = [_upload(client, csrf).json()["url"] for _ in range(4)]
    response = _review(client, csrf, product_id, photos=urls)
    assert response.status_code == 400 and "até 3" in response.json()["error"]


def test_avaliacao_da_loja_nao_aceita_fotos(client, make_customer):
    response = client.post("/api/v1/public/reviews", json={"rating": 5, "comment": "Atendimento ótimo", "tags": ["Bem embalado"]},
                           headers={"x-csrf-token": make_customer()})
    assert response.status_code == 400


def test_envio_de_foto_confere_o_arquivo(client, make_customer):
    assert client.post("/api/v1/public/reviews/photos", files={"image": ("a.jpg", JPEG, "image/jpeg")}).status_code == 401
    csrf = make_customer()
    assert _upload(client, csrf, b"<?php echo 1;", "image/jpeg").status_code == 400
    assert _upload(client, csrf, b"GIF89a" + b"0" * 50, "image/gif").status_code == 400
    assert _upload(client, csrf, b"\xff\xd8\xff" + b"0" * (5 * 1024 * 1024), "image/jpeg").status_code == 400
    response = _upload(client, csrf, PNG, "image/png")
    assert response.status_code == 201 and response.json()["url"].endswith(".png")


def test_variacao_comprada_mostra_so_opcoes_de_lista(client, db, make_customer, make_product):
    product_id = make_product(custom_options=[
        {"name": "Cor", "type": "select", "options": ["Branca", "Preta"]},
        {"name": "Nome na caneca", "type": "text"},
    ])
    csrf = make_customer(email="ana@exemplo.com", name="Ana Paula")
    customer_id = db.execute("SELECT customer_id FROM customer_accounts WHERE email='ana@exemplo.com'").fetchone()["customer_id"]
    db.execute(
        "INSERT INTO orders(order_number,customer_id,customer_name,customer_email,total,items,status,payment_status) VALUES('CR-V',%s,'Ana','ana@exemplo.com',35,%s,'recebido','pago')",
        (customer_id, Jsonb([{"product_id": product_id, "title": "Caneca", "quantity": 1, "customizations": {"Cor": "Preta", "Nome na caneca": "Ana Paula"}}])),
    )
    assert _review(client, csrf, product_id).status_code == 201
    db.execute("UPDATE reviews SET approved=true")
    review = _product_page(client, db, product_id)["reviews"][0]
    assert review["variant"] == {"Cor": "Preta"}  # o nome escrito na caneca não aparece


def test_botao_util_conta_um_voto_por_pessoa(client, db, make_customer, make_product):
    product_id = make_product()
    _review(client, make_customer(), product_id)
    review_id = db.execute("SELECT id FROM reviews").fetchone()["id"]
    client.cookies.clear()
    url = f"/api/v1/public/reviews/{review_id}/helpful"
    assert client.post(url).status_code == 404  # ainda não publicada

    db.execute("UPDATE reviews SET approved=true")
    assert client.post(url).json() == {"helpful": 1}
    assert client.post(url).json() == {"helpful": 1}  # mesma pessoa não vota duas vezes
    assert client.post(url, headers={"user-agent": "outro-navegador"}).json() == {"helpful": 2}
    assert _product_page(client, db, product_id)["reviews"][0]["helpful"] == 2
    assert client.post("/api/v1/public/reviews/nao-e-um-id/helpful").status_code == 404


def test_avaliacao_geral_da_loja_nao_recebe_voto(client, db, make_customer):
    client.post("/api/v1/public/reviews", json={"rating": 5, "comment": "Amei a loja"}, headers={"x-csrf-token": make_customer()})
    db.execute("UPDATE reviews SET approved=true")
    review_id = db.execute("SELECT id FROM reviews").fetchone()["id"]
    assert client.post(f"/api/v1/public/reviews/{review_id}/helpful").status_code == 404
