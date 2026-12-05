"""Configurações compartilhadas pelas páginas de novidades e de conteúdo."""
import pytest

pytestmark = pytest.mark.e2e


@pytest.mark.parametrize("path", ["/novidades", "/pagina/exemplo"])
@pytest.mark.parametrize("available", [True, False])
def test_configuracoes_da_pagina(page, path, available):
    requests = []

    def settings(route):
        requests.append(route.request.url)
        if not available:
            route.fulfill(status=503, body="Indisponível")
            return
        route.fulfill(json={"settings": {
            "header_menu": {"items": [{"label": "Empresa", "url": "/#sobre"}]},
            "company": {"name": "Loja de teste"},
            "branding": {"logo": "/assets/criattiva-favicon.png", "primaryColor": "#123456"},
        }})

    page.route("**/api/v1/public/home", settings)
    page.route("**/api/v1/public/news", lambda route: route.fulfill(json=[{"title": "Lançamento"}]))
    page.route("**/api/v1/public/pages/exemplo", lambda route: route.fulfill(json={"title": "Exemplo", "content": "Texto"}))
    page.goto(path, wait_until="networkidle")

    assert len(requests) == 1
    if path == "/novidades":
        assert page.locator(".news-card h3").inner_text() == "Lançamento"
    else:
        assert page.locator(".page-body").inner_text() == "Texto"
    if available:
        assert page.locator(".main-nav a").get_attribute("href") == "/sobre"
        assert page.locator(".store-brand img").first.get_attribute("alt") == "Loja de teste"
        color = page.evaluate("document.documentElement.style.getPropertyValue('--brand')")
        assert color == ("#123456" if path == "/novidades" else "")
    else:
        assert page.locator(".main-nav a").first.inner_text() == "Início"
