"""Fluxos principais no navegador: vitrine, compra, painel, teclado e acessibilidade (axe)."""
import json
from pathlib import Path

import pytest

pytestmark = pytest.mark.e2e


# ---------- Loja ----------

def test_vitrine_mostra_produto_e_adiciona_na_sacola(page, seed_product):
    seed_product("Caneca Criativa")
    page.goto("/")
    page.get_by_text("Caneca Criativa").first.wait_for()
    page.locator("[data-add]").first.click()
    assert page.text_content("#cart-count") == "1"
    assert page.locator(".cart-drawer").get_by_text("Caneca Criativa").count() >= 1


def test_compra_completa_com_login(page, seed_product, seed_customer, e2e_db):
    seed_product("Caneca Criativa", stock=3)
    email, password = seed_customer()
    page.goto("/")
    page.locator("[data-add]").first.click()
    page.locator("[data-checkout]").first.click()
    page.wait_for_selector("#customer-auth-form")
    page.fill("#customer-auth-form [name=email]", email)
    page.fill("#customer-auth-form [name=password]", password)
    page.click("#customer-auth-form button[type=submit]")
    page.wait_for_selector("#checkout-form")
    form = page.locator("#checkout-form")
    form.locator("[name=name]").fill("Ana Cliente")
    form.locator("[name=phone]").fill("83999990000")
    form.locator("[name=street]").fill("Rua das Flores")
    form.locator("[name=number]").fill("10")
    form.locator("[name=zip]").fill("58580111")
    form.locator("[name=city]").fill("Serra Branca")
    form.locator("[name=shippingMethod]").select_option("Busca na Loja")
    form.locator("[name=paymentMethod]").select_option("Dinheiro")
    form.locator("button[type=submit]").click()
    page.wait_for_selector(".checkout-success")
    assert "Pedido registrado" in page.text_content(".checkout-success")
    order = e2e_db.execute("SELECT customer_email,payment_method,status FROM orders").fetchone()
    assert order == {"customer_email": email, "payment_method": "Dinheiro", "status": "recebido"}
    assert e2e_db.execute("SELECT stock FROM products").fetchone()["stock"] == 2


def test_cliente_avalia_a_loja_e_a_avaliacao_aparece_depois_de_aprovada(page, seed_customer, e2e_db):
    email, password = seed_customer(name="Ana Cliente Souza")
    page.goto("/")
    section = page.locator("#avaliacoes")
    section.get_by_text("Ainda não há avaliações publicadas.").wait_for()
    section.locator("[data-review-open]").click()
    page.wait_for_selector("#customer-auth-form")
    page.fill("#customer-auth-form [name=email]", email)
    page.fill("#customer-auth-form [name=password]", password)
    page.click("#customer-auth-form button[type=submit]")
    page.wait_for_selector("#review-form")
    assert "Ana S." in page.text_content(".review-note")
    page.click("label[for=nota-4]")
    page.fill("#review-comment", "Atendimento muito carinhoso e entrega rápida.")
    page.click("#review-form button[type=submit]")
    page.wait_for_selector(".review-sent")
    review = e2e_db.execute("SELECT rating,approved FROM reviews").fetchone()
    assert review == {"rating": 4, "approved": False}

    e2e_db.execute("UPDATE reviews SET approved=true")
    page.reload()
    card = page.locator("#avaliacoes .review-card")
    card.wait_for()
    assert "Atendimento muito carinhoso" in card.text_content()
    assert "Ana S." in card.text_content()
    assert page.locator("#avaliacoes .review-summary").text_content().startswith("4")


# SDK falso do Mercado Pago: desenha um botão no lugar do formulário e entrega um token de teste ao onSubmit,
# como o Card Payment Brick faz depois que o cliente digita o cartão.
FAKE_MERCADOPAGO_SDK = """
window.MercadoPago = function (publicKey) {
  this.bricks = function () {
    return { create: async function (name, containerId, settings) {
      const box = document.getElementById(containerId);
      box.innerHTML = '<button type="button" id="fake-card-pay">Pagar (teste)</button>';
      box.querySelector('button').addEventListener('click', function () {
        settings.callbacks.onSubmit({ token: 'tok-teste-123456', payment_method_id: 'visa', issuer_id: '25', installments: 1,
          payer: { email: 'ana@exemplo.com', identification: { type: 'CPF', number: '12345678909' } } }).catch(function () {});
      });
      settings.callbacks.onReady();
      return { unmount: async function () { box.innerHTML = ''; } };
    } };
  };
};
"""


def test_compra_com_cartao_pelo_mercado_pago(page, seed_product, seed_customer, e2e_db, monkeypatch):
    from app.core import config
    from app.services import mercadopago

    monkeypatch.setattr(config, "MERCADOPAGO_PUBLIC_KEY", "TEST-public-key")
    monkeypatch.setattr(config, "MERCADOPAGO_ACCESS_TOKEN", "TEST-access-token")
    charged = []
    monkeypatch.setattr(mercadopago, "create_payment", lambda payload, key: charged.append(payload) or {
        "id": 77, "status": "approved", "status_detail": "accredited", "transaction_amount": payload["transaction_amount"],
        "installments": 1, "payment_method_id": "visa"})
    page.route("https://sdk.mercadopago.com/js/v2", lambda route: route.fulfill(content_type="application/javascript", body=FAKE_MERCADOPAGO_SDK))

    seed_product("Caneca Criativa", stock=3)
    email, password = seed_customer()
    page.goto("/")
    page.locator("[data-add]").first.click()
    page.locator("[data-checkout]").first.click()
    page.wait_for_selector("#customer-auth-form")
    page.fill("#customer-auth-form [name=email]", email)
    page.fill("#customer-auth-form [name=password]", password)
    page.click("#customer-auth-form button[type=submit]")
    page.wait_for_selector("#checkout-form")
    form = page.locator("#checkout-form")
    for field, value in {"name": "Ana Cliente", "phone": "83999990000", "street": "Rua das Flores", "number": "10", "zip": "58580111", "city": "Serra Branca"}.items():
        form.locator(f"[name={field}]").fill(value)
    form.locator("[name=shippingMethod]").select_option("Busca na Loja")
    form.locator("[name=paymentMethod]").select_option("Cartão")
    assert "Mercado Pago" in page.text_content("#payment-note")
    form.locator("button[type=submit]").click()
    page.wait_for_selector("#fake-card-pay")
    assert e2e_db.execute("SELECT status FROM orders").fetchone()["status"] == "aguardando_pagamento"
    page.click("#fake-card-pay")
    page.wait_for_selector(".checkout-success")
    assert "Pedido pago" in page.text_content(".checkout-success")
    assert e2e_db.execute("SELECT status,payment_status FROM orders").fetchone() == {"status": "recebido", "payment_status": "pago"}
    assert charged and charged[0]["transaction_amount"] == 35.0


def test_esc_fecha_a_janela_de_login(page):
    page.goto("/")
    page.click("#customer-account-trigger")
    page.wait_for_selector("#account-modal.open")
    page.keyboard.press("Escape")
    page.wait_for_selector("#account-modal.open", state="detached")


def test_link_para_pular_ao_conteudo(page):
    page.goto("/")
    page.keyboard.press("Tab")
    skip = page.locator(".skip-link")
    assert skip.evaluate("element => element === document.activeElement")
    assert skip.bounding_box()["y"] >= 0


# ---------- Painel ----------

def test_painel_cria_produto_pelo_formulario(admin_page, e2e_db):
    page = admin_page
    page.click(".nav-item[data-page=products]")
    page.click("[data-create=products]")
    page.wait_for_selector("#resource-form")
    page.fill("#field-title", "Agenda Floral")
    page.fill("#field-price", "49.90")
    page.fill("#field-stock", "4")
    page.click("#resource-form button[type=submit]")
    page.wait_for_selector("#resource-form", state="detached")
    page.get_by_text("Agenda Floral").first.wait_for()
    assert e2e_db.execute("SELECT slug,stock FROM products").fetchone() == {"slug": "agenda-floral", "stock": 4}


def test_painel_pagina_e_filtra_pedidos(admin_page, e2e_db):
    for number in range(25):
        status = "cancelado" if number % 5 == 0 else "recebido"
        e2e_db.execute("INSERT INTO orders(order_number,customer_name,status) VALUES(%s,'Cliente',%s)", (f"CR-{number:03d}", status))
    page = admin_page
    page.click(".nav-item[data-page=orders]")
    page.wait_for_selector("#table-pager >> text=Página 1 de 2")
    page.click("[data-list-page='2']")
    page.wait_for_selector("#table-pager >> text=Página 2 de 2")
    page.select_option("[data-list-filter=status]", "cancelado")
    page.wait_for_selector("#table-count >> text=5 registros")


def test_modal_do_painel_e_acessivel_pelo_teclado(admin_page):
    page = admin_page
    page.click(".nav-item[data-page=categories]")
    opener = page.locator("[data-create=categories]").first
    opener.focus()
    page.keyboard.press("Enter")
    dialog = page.locator("#modal-root [role=dialog]")
    dialog.wait_for()
    assert dialog.get_attribute("aria-modal") == "true"
    assert page.locator(f"#{dialog.get_attribute('aria-labelledby')}").count() == 1
    assert page.evaluate("document.activeElement.closest('[role=dialog]') !== null")
    page.keyboard.press("Escape")
    dialog.wait_for(state="detached")
    assert page.evaluate("document.activeElement.matches('[data-create=categories]')")


def test_menu_do_painel_marca_a_secao_atual(admin_page):
    admin_page.click(".nav-item[data-page=orders]")
    assert admin_page.get_attribute(".nav-item[data-page=orders]", "aria-current") == "page"
    assert admin_page.get_attribute(".nav-item[data-page=dashboard]", "aria-current") is None


# ---------- Acessibilidade automática (axe-core, regras WCAG 2.1 A e AA) ----------

def _axe_violations(page) -> list[str]:
    axe = pytest.importorskip("axe_playwright_python")
    page.evaluate((Path(axe.__file__).parent / "axe.min.js").read_text(encoding="utf-8"))
    result = page.evaluate(
        "async () => (await axe.run(document, {runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa']}}))"
        ".violations.map(v => `${v.id}: ${v.nodes.map(n => n.target.join(' ')).slice(0, 3).join(', ')}`)"
    )
    return json.loads(json.dumps(result))


@pytest.mark.parametrize("path", ["/", "/novidades", "/pagina/sobre", "/admin"])
def test_paginas_sem_problemas_de_acessibilidade(page, seed_product, path):
    seed_product("Caneca Criativa")
    page.goto(path)
    page.wait_for_load_state("networkidle")
    assert _axe_violations(page) == []


def test_painel_e_formulario_sem_problemas_de_acessibilidade(admin_page):
    page = admin_page
    assert _axe_violations(page) == []
    page.click(".nav-item[data-page=products]")
    page.click("[data-create=products]")
    page.wait_for_selector("#resource-form")
    page.wait_for_timeout(300)  # espera a animação de abertura da janela
    assert _axe_violations(page) == []
