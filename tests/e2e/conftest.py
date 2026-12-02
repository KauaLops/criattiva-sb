"""Testes no navegador (Playwright) contra um servidor de verdade, usando o mesmo banco de teste.

Rodam só quando o Playwright e um Chromium estão instalados:
    python -m pip install -r requirements-dev.txt
    python -m playwright install chromium
Sem isso, são pulados. E2E_BROWSER pode apontar para um Chrome já instalado.
"""
import os
import socket
import threading
import time

import pytest

ADMIN_EMAIL = "dono@criattiva.test"
ADMIN_PASSWORD = "senha-forte-123"
CUSTOMER_PASSWORD = "senha-do-cliente-1"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="session")
def live_server(database):
    """Sobe a aplicação com o Uvicorn numa thread e devolve o endereço base."""
    import uvicorn

    from app.db import pool
    from app.main import app

    opened_here = pool.closed
    if opened_here:
        pool.open()
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, lifespan="off", ws="none", log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 10
    while not server.started:
        if time.time() > deadline:
            pytest.fail("O servidor de teste não iniciou.")
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)
    if opened_here:
        pool.close()


@pytest.fixture(scope="session")
def browser():
    playwright_api = pytest.importorskip("playwright.sync_api")
    with playwright_api.sync_playwright() as playwright:
        options = {"args": ["--no-sandbox"]}
        if os.getenv("E2E_BROWSER"):
            options["executable_path"] = os.environ["E2E_BROWSER"]
        try:
            instance = playwright.chromium.launch(**options)
        except Exception as error:  # navegador não instalado
            pytest.skip(f"Chromium indisponível para os testes no navegador: {error}")
        yield instance
        instance.close()


@pytest.fixture
def page(browser, live_server):
    """Página nova por teste. Erros de JavaScript fazem o teste falhar."""
    context = browser.new_context(base_url=live_server, viewport={"width": 1280, "height": 900}, locale="pt-BR")
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    yield page
    context.close()
    assert errors == [], f"Erros de JavaScript na página: {errors}"


@pytest.fixture
def e2e_db(database):
    import psycopg
    from psycopg.rows import dict_row

    with psycopg.connect(database, autocommit=True, row_factory=dict_row) as connection:
        yield connection


@pytest.fixture
def seed_product(e2e_db):
    def create(title="Caneca Criativa", price="35.00", stock=5):
        slug = title.lower().replace(" ", "-")
        return str(e2e_db.execute(
            "INSERT INTO products(title,slug,price,stock,active) VALUES(%s,%s,%s,%s,true) RETURNING id", (title, slug, price, stock)
        ).fetchone()["id"])

    return create


@pytest.fixture
def seed_admin(e2e_db):
    from app.security import hash_password

    e2e_db.execute(
        "INSERT INTO admins(name,email,password_hash,role) VALUES('Dono',%s,%s,'principal')", (ADMIN_EMAIL, hash_password(ADMIN_PASSWORD))
    )
    return ADMIN_EMAIL, ADMIN_PASSWORD


@pytest.fixture
def seed_customer(e2e_db):
    from datetime import datetime, timezone

    from app.security import hash_password

    def create(email="ana@exemplo.com", name="Ana Cliente"):
        customer_id = e2e_db.execute("INSERT INTO customers(name,email) VALUES(%s,%s) RETURNING id", (name, email)).fetchone()["id"]
        e2e_db.execute(
            "INSERT INTO customer_accounts(customer_id,email,password_hash,email_verified_at) VALUES(%s,%s,%s,%s)",
            (customer_id, email, hash_password(CUSTOMER_PASSWORD), datetime.now(timezone.utc)),
        )
        return email, CUSTOMER_PASSWORD

    return create


@pytest.fixture
def admin_page(page, seed_admin):
    email, password = seed_admin
    page.goto("/admin")
    page.fill("#login-form [name=email]", email)
    page.fill("#login-form [name=password]", password)
    page.click("#login-form button[type=submit]")
    page.wait_for_selector(".metric-card")
    return page
