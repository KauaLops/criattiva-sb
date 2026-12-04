"""Avaliações de clientes reais: conta confirmada, moderação da equipe e selo de compra verificada."""

from psycopg.types.json import Jsonb


def _review(client, csrf, rating=5, comment="Amei o quadro, ficou lindo!"):
    return client.post("/api/v1/public/reviews", json={"rating": rating, "comment": comment}, headers={"x-csrf-token": csrf})


def _approve_all(db, featured_comment=None):
    db.execute("UPDATE reviews SET approved=true")
    if featured_comment:
        db.execute("UPDATE reviews SET featured=true WHERE comment=%s", (featured_comment,))


def test_avaliacao_so_aparece_depois_da_aprovacao(client, make_customer, db):
    csrf = make_customer(name="Maria da Silva Souza")
    assert _review(client, csrf).status_code == 201
    home = client.get("/api/v1/public/home").json()
    assert home["reviews"] == []
    assert home["reviewSummary"] == {"total": 0, "average": None, "distribution": {"5": 0, "4": 0, "3": 0, "2": 0, "1": 0}}

    _approve_all(db)
    home = client.get("/api/v1/public/home").json()
    assert [(item["customer_name"], item["rating"]) for item in home["reviews"]] == [("Maria S.", 5)]
    assert home["reviewSummary"] == {"total": 1, "average": 5.0, "distribution": {"5": 1, "4": 0, "3": 0, "2": 0, "1": 0}}


def test_loja_nao_expoe_nome_completo_nem_email(client, make_customer, db):
    csrf = make_customer(email="joana@exemplo.com", name="Joana Pereira Lima")
    _review(client, csrf)
    _approve_all(db)
    review = client.get("/api/v1/public/home").json()["reviews"][0]
    assert set(review) == {"customer_name", "rating", "comment", "created_at", "verified_purchase", "tags", "photos", "product"}
    assert review["customer_name"] == "Joana L."


def test_cada_conta_avalia_a_loja_uma_vez(client, make_customer):
    csrf = make_customer()
    assert _review(client, csrf).status_code == 201
    second = _review(client, csrf, comment="Outra opinião")
    assert second.status_code == 409
    assert "já avaliou" in second.json()["error"]


def test_conta_sem_email_confirmado_nao_aparece(client, make_customer, db):
    make_customer(email="fantasma@exemplo.com", name="Conta Falsa", verified=False, login=False)
    account = db.execute("SELECT id FROM customer_accounts WHERE email='fantasma@exemplo.com'").fetchone()
    db.execute(
        "INSERT INTO reviews(customer_account_id,customer_name,rating,comment,approved) VALUES(%s,'Conta Falsa',5,'Excelente',true)",
        (account["id"],),
    )
    assert client.get("/api/v1/public/home").json()["reviews"] == []


def test_selo_de_compra_verificada(client, make_customer, db):
    csrf = make_customer(email="compradora@exemplo.com", name="Ana Compradora")
    customer = db.execute("SELECT customer_id FROM customer_accounts WHERE email='compradora@exemplo.com'").fetchone()
    _review(client, csrf)
    _approve_all(db)
    assert client.get("/api/v1/public/home").json()["reviews"][0]["verified_purchase"] is False

    db.execute(
        """INSERT INTO orders(order_number,customer_id,customer_name,customer_email,total,items,delivery,status,payment_method,payment_status)
           VALUES('CR-1',%s,'Ana','compradora@exemplo.com',50,%s,%s,'recebido','Pix','pago')""",
        (customer["customer_id"], Jsonb([]), Jsonb({})),
    )
    assert client.get("/api/v1/public/home").json()["reviews"][0]["verified_purchase"] is True

    db.execute("UPDATE orders SET status='cancelado'")
    assert client.get("/api/v1/public/home").json()["reviews"][0]["verified_purchase"] is False


def test_destacadas_aparecem_primeiro(client, make_customer, db):
    _review(client, make_customer(email="a@exemplo.com", name="Primeira Pessoa"), rating=4, comment="Muito bom")
    client.cookies.clear()
    _review(client, make_customer(email="b@exemplo.com", name="Segunda Pessoa"), rating=5, comment="Perfeito")
    _approve_all(db, featured_comment="Muito bom")
    home = client.get("/api/v1/public/home").json()
    assert [item["comment"] for item in home["reviews"]] == ["Muito bom", "Perfeito"]
    assert home["reviewSummary"] == {"total": 2, "average": 4.5, "distribution": {"5": 1, "4": 1, "3": 0, "2": 0, "1": 0}}


def test_home_mostra_so_as_melhores_avaliacoes(client, make_customer, db):
    """O carrossel da home só leva notas 4 e 5; a média e as barras continuam contando todas."""
    for index, rating in enumerate([5, 4, 3, 1]):
        client.cookies.clear()
        _review(client, make_customer(email=f"nota{index}@exemplo.com", name=f"Pessoa {index} Teste"), rating=rating, comment=f"Nota {rating}")
    _approve_all(db)
    home = client.get("/api/v1/public/home").json()
    assert [item["rating"] for item in home["reviews"]] == [5, 4]
    assert home["reviewSummary"]["total"] == 4 and home["reviewSummary"]["average"] == 3.3
    assert home["reviewSummary"]["distribution"] == {"5": 1, "4": 1, "3": 1, "2": 0, "1": 1}


def test_home_mostra_o_produto_da_avaliacao(client, make_customer, db):
    csrf = make_customer(email="produto@exemplo.com", name="Clara Produto")
    product = db.execute(
        "INSERT INTO products(title,slug,price,active) VALUES('Caneca Teste','caneca-teste',30,true) RETURNING id"
    ).fetchone()
    account = db.execute("SELECT id FROM customer_accounts WHERE email='produto@exemplo.com'").fetchone()
    db.execute(
        "INSERT INTO reviews(product_id,customer_account_id,customer_name,rating,comment,approved,tags) VALUES(%s,%s,'Clara Produto',5,'Linda',true,%s)",
        (product["id"], account["id"], ["Ótimo acabamento"]),
    )
    review = client.get("/api/v1/public/home").json()["reviews"][0]
    assert review["product"] == {"title": "Caneca Teste", "slug": "caneca-teste"}
    assert review["tags"] == ["Ótimo acabamento"]
    db.execute("UPDATE products SET active=false")
    assert client.get("/api/v1/public/home").json()["reviews"][0]["product"] is None
