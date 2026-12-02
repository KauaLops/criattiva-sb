"""Contas de cliente: DTOs, códigos por e-mail, login com Google e redefinição de senha."""
import pytest

from app.core.errors import DomainError
from app.schemas.customer_auth import CodeRequest, LoginRequest, RegisterRequest, normalize_email
from app.services.customer_accounts import google_avatar

PASSWORD = "senha-segura-123"


@pytest.fixture
def smtp(monkeypatch):
    from app.services import customer_email

    for key, value in {"SMTP_HOST": "smtp.teste", "SMTP_USER": "loja@teste", "SMTP_PASS": "x"}.items():
        monkeypatch.setenv(key, value)
    sent = {}
    monkeypatch.setattr(customer_email, "send_verification_code", lambda email, name, code: sent.__setitem__(email, code))
    monkeypatch.setattr(customer_email, "send_password_reset_code", lambda email, name, code: sent.__setitem__(email, code))
    return sent


@pytest.fixture
def google(monkeypatch):
    """Liga o login com Google e devolve uma função que define a identidade "confirmada" pelo Google."""
    from app.api.routes import customer_auth as routes
    from app.services import customer_accounts

    monkeypatch.setattr(routes, "GOOGLE_CLIENT_ID", "cliente-teste.apps.googleusercontent.com")
    identity = {}
    monkeypatch.setattr(customer_accounts, "verify_google_identity", lambda credential, client_id: dict(identity))

    def set_identity(**values):
        identity.clear()
        identity.update({"email_verified": True, **values})

    return set_identity


# ---------- DTOs (sem banco) ----------

def test_email_e_normalizado():
    assert normalize_email("  Ana@Exemplo.COM ") == "ana@exemplo.com"
    with pytest.raises(DomainError):
        normalize_email("sem-arroba")


def test_cadastro_valida_email_antes_do_nome():
    with pytest.raises(DomainError, match="e-mail"):
        RegisterRequest.from_payload({"name": "", "email": "x"})
    with pytest.raises(DomainError, match="nome"):
        RegisterRequest.from_payload({"name": "  ", "email": "a@b.com"})


@pytest.mark.parametrize("code", ["", "12345", "1234567", "abcdef"])
def test_codigo_precisa_ter_seis_numeros(code):
    with pytest.raises(DomainError, match="seis números"):
        CodeRequest.from_payload({"email": "a@b.com", "code": code})


def test_login_exige_senha():
    with pytest.raises(DomainError, match="senha"):
        LoginRequest.from_payload({"email": "a@b.com", "password": ""})


def test_foto_do_google_so_de_dominio_do_google():
    assert google_avatar("https://lh3.googleusercontent.com/a/foto") == "https://lh3.googleusercontent.com/a/foto"
    assert google_avatar("http://lh3.googleusercontent.com/a/foto") is None
    assert google_avatar("https://googleusercontent.com.evil.test/foto") is None


# ---------- Cadastro e confirmação ----------

def test_cadastro_sem_smtp_nao_grava_nada(client, db, monkeypatch):
    for key in ("SMTP_HOST", "SMTP_USER", "SMTP_PASS"):
        monkeypatch.delenv(key, raising=False)
    response = client.post("/api/store/auth/register", json={"name": "Rui", "email": "rui@exemplo.com", "password": PASSWORD})
    assert response.status_code == 503
    assert db.execute("SELECT count(*)::int AS n FROM customer_accounts").fetchone()["n"] == 0


def test_senha_curta_e_recusada(client, smtp):
    response = client.post("/api/store/auth/register", json={"name": "Rui", "email": "rui@exemplo.com", "password": "curta"})
    assert response.status_code == 400
    assert "12 a 72" in response.json()["error"]


def test_codigo_errado_conta_tentativas_e_bloqueia_apos_dez(client, smtp, db):
    client.post("/api/store/auth/register", json={"name": "Lia", "email": "lia@exemplo.com", "password": PASSWORD})
    right = smtp["lia@exemplo.com"]
    wrong = "000000" if right != "000000" else "111111"
    for _ in range(10):
        assert client.post("/api/store/auth/verify", json={"email": "lia@exemplo.com", "code": wrong}).status_code == 400
    assert db.execute("SELECT attempts FROM customer_email_verifications").fetchone()["attempts"] == 10
    from app.services import rate_limit

    rate_limit._rate_hits.clear()  # o limite por IP é outra proteção; aqui vale o limite do próprio código
    assert client.post("/api/store/auth/verify", json={"email": "lia@exemplo.com", "code": right}).status_code == 400


def test_login_antes_de_confirmar_o_email(client, smtp):
    client.post("/api/store/auth/register", json={"name": "Lia", "email": "lia@exemplo.com", "password": PASSWORD})
    response = client.post("/api/store/auth/login", json={"email": "lia@exemplo.com", "password": PASSWORD})
    assert response.status_code == 403


# ---------- Google ----------

def test_google_cria_conta_nova(client, google, db):
    google(sub="g-1", email="Gil@Exemplo.com", name="Gil", picture="https://evil.test/x.png")
    response = client.post("/api/store/auth/google", json={"credential": "token"})
    assert response.status_code == 200, response.text
    account = response.json()["account"]
    assert (account["email"], account["name"], account["google_connected"], account["avatar_url"]) == ("gil@exemplo.com", "Gil", True, None)
    assert client.get("/api/store/auth/me").status_code == 200


def test_google_vincula_conta_existente_e_recusa_outro_google(client, google, make_customer, db):
    make_customer(email="eva@exemplo.com", name="Eva", login=False)
    google(sub="g-eva", email="eva@exemplo.com", name="Eva Google")
    assert client.post("/api/store/auth/google", json={"credential": "token"}).status_code == 200
    assert db.execute("SELECT google_sub FROM customer_accounts WHERE email='eva@exemplo.com'").fetchone()["google_sub"] == "g-eva"
    client.cookies.clear()
    google(sub="g-outro", email="eva@exemplo.com", name="Outra")
    assert client.post("/api/store/auth/google", json={"credential": "token"}).status_code == 409


def test_google_sem_email_confirmado(client, google):
    google(sub="g-2", email="x@exemplo.com", email_verified=False)
    assert client.post("/api/store/auth/google", json={"credential": "token"}).status_code == 401


def test_google_desligado_sem_client_id(client, monkeypatch):
    from app.api.routes import customer_auth as routes

    monkeypatch.setattr(routes, "GOOGLE_CLIENT_ID", "")
    assert client.post("/api/store/auth/google", json={"credential": "token"}).status_code == 503


# ---------- Senha e sessões ----------

def test_recuperacao_de_email_desconhecido_responde_igual(client, smtp):
    response = client.post("/api/store/auth/password/recovery", json={"email": "ninguem@exemplo.com"})
    assert response.status_code == 200
    assert "Se a conta estiver cadastrada" in response.json()["message"]
    assert smtp == {}


def test_redefinir_senha_encerra_sessoes(client, smtp, make_customer, db):
    make_customer(email="teo@exemplo.com")
    assert client.get("/api/store/auth/me").status_code == 200
    client.post("/api/store/auth/password/recovery", json={"email": "teo@exemplo.com"})
    response = client.post("/api/store/auth/password/reset", json={"email": "teo@exemplo.com", "code": smtp["teo@exemplo.com"], "password": "outra-senha-forte"})
    assert response.status_code == 200, response.text
    assert db.execute("SELECT count(*)::int AS n FROM customer_sessions").fetchone()["n"] == 0
    assert client.get("/api/store/auth/me").status_code == 401


def test_sair_apaga_a_sessao(client, make_customer, db):
    csrf = make_customer(email="ivo@exemplo.com")
    assert client.post("/api/store/auth/logout", headers={"x-csrf-token": csrf}).status_code == 200
    assert db.execute("SELECT count(*)::int AS n FROM customer_sessions").fetchone()["n"] == 0


def test_smtp_from_vazio_usa_o_usuario_do_smtp(monkeypatch):
    from app.services.customer_email import smtp_settings

    monkeypatch.setenv("SMTP_HOST", "smtp.exemplo.test")
    monkeypatch.setenv("SMTP_USER", "loja@exemplo.test")
    monkeypatch.setenv("SMTP_PASS", "senha-de-app")
    monkeypatch.setenv("SMTP_FROM", "")
    assert smtp_settings().sender == "loja@exemplo.test"
    monkeypatch.setenv("SMTP_FROM", "Criattiva <contato@exemplo.test>")
    assert smtp_settings().sender == "Criattiva <contato@exemplo.test>"
