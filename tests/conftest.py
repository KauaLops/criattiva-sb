"""Configuração dos testes.

Os testes de banco usam TEST_DATABASE_URL. O esquema "public" desse banco é APAGADO
e recriado a cada execução: nunca aponte para o banco da loja.
"""
import os
from decimal import Decimal
from pathlib import Path

import pytest

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "")
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["APP_ENV"] = "development"
os.environ.setdefault("SESSION_SECRET", "segredo-de-teste-com-mais-de-32-caracteres")
# As credenciais do Mercado Pago do .env local não valem nos testes: cada teste liga o que precisa.
for _key in ("MERCADOPAGO_PUBLIC_KEY", "MERCADOPAGO_ACCESS_TOKEN", "MERCADOPAGO_WEBHOOK_SECRET"):
    os.environ[_key] = ""

ROOT = Path(__file__).resolve().parents[1]


def _locations(postal_code: str) -> dict:
    # Origem em Serra Branca, um CEP na mesma cidade e outro em Campina Grande (~100 km em linha reta).
    table = {
        "58580000": {"city": "Serra Branca", "state": "PB", "coordinates": (-7.4828, -36.6647)},
        "58580111": {"city": "Serra Branca", "state": "PB", "coordinates": (-7.4830, -36.6650)},
        "58400000": {"city": "Campina Grande", "state": "PB", "coordinates": (-7.2307, -35.8811)},
        "58300000": {"city": "Santa Rita", "state": "PB", "coordinates": None},
    }
    if postal_code not in table:
        from app.services.shipping import ShippingCalculationError

        raise ShippingCalculationError("Não encontramos esse CEP. Confira o endereço e tente novamente.")
    return table[postal_code]


@pytest.fixture(autouse=True)
def fake_postal_codes(monkeypatch):
    """Evita chamadas às APIs de CEP durante os testes."""
    from app.services import shipping

    monkeypatch.setattr(shipping, "lookup_postal_code", _locations)
    # Sem internet nos testes: o centro da cidade (OpenStreetMap) não é consultado.
    monkeypatch.setattr(shipping, "city_coordinates", lambda _city, _state: None)


@pytest.fixture(autouse=True)
def reset_rate_limit():
    from app.services import rate_limit

    rate_limit._rate_hits.clear()
    yield
    rate_limit._rate_hits.clear()


@pytest.fixture(scope="session")
def database():
    if not TEST_DATABASE_URL:
        pytest.skip("Defina TEST_DATABASE_URL para rodar os testes com banco.")
    import psycopg

    from app.migrations import apply_migrations

    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as connection:
        connection.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
        apply_migrations(connection)
    return TEST_DATABASE_URL


@pytest.fixture(scope="session")
def client(database):
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app, client=("127.0.0.1", 50000)) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def logout_between_tests(request):
    yield
    if "client" in request.fixturenames:
        request.getfixturevalue("client").cookies.clear()


@pytest.fixture
def db(client):
    import psycopg
    from psycopg.rows import dict_row

    with psycopg.connect(TEST_DATABASE_URL, autocommit=True, row_factory=dict_row) as connection:
        yield connection


@pytest.fixture(autouse=True)
def clean_tables(request):
    yield
    if "database" not in request.fixturenames:
        return
    import psycopg

    with psycopg.connect(TEST_DATABASE_URL, autocommit=True) as connection:
        connection.execute(
            "TRUNCATE card_payments, banners, order_events, orders, customer_sessions, customer_email_verifications, customer_password_resets, "
            "customer_accounts, customers, products, categories, reviews, quote_requests, "
            "admin_sessions, admin_password_resets, audit_logs, admins RESTART IDENTITY CASCADE"
        )


@pytest.fixture
def make_product(db):
    def create(title="Caneca personalizada", price="35.00", stock=5, made_to_order=False, custom_options=None):
        from psycopg.types.json import Jsonb

        slug = title.lower().replace(" ", "-")
        row = db.execute(
            "INSERT INTO products(title,slug,price,stock,made_to_order,custom_options) VALUES(%s,%s,%s,%s,%s,%s) RETURNING id",
            (title, slug, Decimal(price), stock, made_to_order, Jsonb(custom_options or [])),
        ).fetchone()
        return str(row["id"])

    return create


@pytest.fixture
def stock_of(db):
    def read(product_id):
        return db.execute("SELECT stock FROM products WHERE id=%s", (product_id,)).fetchone()["stock"]

    return read


@pytest.fixture
def make_admin(db):
    def create(email="dono@criattiva.test", role="principal", password="senha-forte-123"):
        from app.security import hash_password

        db.execute(
            "INSERT INTO admins(name,email,password_hash,role) VALUES(%s,%s,%s,%s)",
            (role.title(), email, hash_password(password), role),
        )
        return email, password

    return create


@pytest.fixture
def login(client):
    def do_login(email, password):
        response = client.post("/api/admin/login", json={"email": email, "password": password})
        assert response.status_code == 200, response.text
        return response.json()["csrfToken"]

    return do_login


@pytest.fixture
def make_customer(db, client):
    """Cria uma conta de cliente confirmada e entra nela. Retorna o token CSRF."""

    def create(email="cliente@exemplo.com", name="Maria Cliente", verified=True, login=True):
        import secrets
        from datetime import datetime, timedelta, timezone

        from app.security import hash_password, make_token, token_hash
        from app.services.customer_auth import CUSTOMER_SESSION_COOKIE

        customer = db.execute("SELECT id FROM customers WHERE lower(email)=lower(%s)", (email,)).fetchone()
        customer_id = customer["id"] if customer else db.execute(
            "INSERT INTO customers(name,email) VALUES(%s,%s) RETURNING id", (name, email)
        ).fetchone()["id"]
        account_id = db.execute(
            "INSERT INTO customer_accounts(customer_id,email,password_hash,email_verified_at) VALUES(%s,%s,%s,%s) RETURNING id",
            (customer_id, email, hash_password("senha-do-cliente-1"), datetime.now(timezone.utc) if verified else None),
        ).fetchone()["id"]
        if not login:
            return None
        token, csrf = make_token(), secrets.token_urlsafe(24)
        db.execute(
            "INSERT INTO customer_sessions(account_id,token_hash,csrf_token,expires_at) VALUES(%s,%s,%s,%s)",
            (account_id, token_hash(token), csrf, datetime.now(timezone.utc) + timedelta(hours=1)),
        )
        client.cookies.set(CUSTOMER_SESSION_COOKIE, token)
        return csrf

    return create


def order_payload(product_id, quantity=1, name="Maria Cliente", zip_code="58580111", payment="Dinheiro", shipping="Entrega a domicílio", **customer_extra):
    customer = {
        "name": name,
        "phone": "83999990000",
        "address": {"street": "Rua das Flores", "number": "10", "zip": zip_code, "city": "Serra Branca", "state": "PB"},
        **customer_extra,
    }
    return {
        "customer": customer,
        "items": [{"id": product_id, "quantity": quantity}],
        "paymentMethod": payment,
        "shippingMethod": shipping,
    }


@pytest.fixture(autouse=True)
def card_payments_available(monkeypatch):
    """Os testes de cartão rodam com o cartão liberado; os de manutenção ligam a chave de novo."""
    from app.core import config

    monkeypatch.setattr(config, "CARD_PAYMENTS_MAINTENANCE", False)
