import logging
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
LOG = logging.getLogger("criattiva")
IS_PRODUCTION = os.getenv("APP_ENV", os.getenv("NODE_ENV", "development")).lower() == "production"
SESSION_COOKIE = "criattiva_admin_session"
SESSION_SECONDS = 12 * 60 * 60
# Versão atual da API. /api (sem versão) continua respondendo para manter compatibilidade.
API_V1_PREFIX = "/api/v1"
LEGACY_API_PREFIX = "/api"
# Documentação interativa em /api/v1/docs: ligada fora de produção; em produção só com API_DOCS=true.
API_DOCS = os.getenv("API_DOCS", "false" if IS_PRODUCTION else "true").strip().lower() == "true"
# Login de clientes com Google (Google Identity Services). Vazio desliga o botão.
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()
PUBLIC_DIR = ROOT / "public"
UPLOAD_DIR = ROOT / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
if IS_PRODUCTION and len(os.getenv("SESSION_SECRET", "")) < 32:
    raise RuntimeError("Configure SESSION_SECRET com pelo menos 32 caracteres em produção.")
# Pagamento com cartão pelo Mercado Pago (Card Payment Brick). Sem as duas chaves, o cartão continua
# sendo combinado com a loja, como antes. Use as credenciais de teste fora de produção.
MERCADOPAGO_PUBLIC_KEY = os.getenv("MERCADOPAGO_PUBLIC_KEY", "").strip()
MERCADOPAGO_ACCESS_TOKEN = os.getenv("MERCADOPAGO_ACCESS_TOKEN", "").strip()
# Chave secreta das notificações (webhooks), em Suas integrações → Webhooks no painel do Mercado Pago.
MERCADOPAGO_WEBHOOK_SECRET = os.getenv("MERCADOPAGO_WEBHOOK_SECRET", "").strip()


def _env_flag(name: str, default: str) -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "sim", "yes", "on"}


# Em manutenção, a loja exibe a opção de cartão, mas bloqueia a compra com ela.
CARD_PAYMENTS_MAINTENANCE = _env_flag("CARD_PAYMENTS_MAINTENANCE", "true")
# Quando ativado, só quem comprou e pagou pode avaliar o produto.
REVIEWS_REQUIRE_PURCHASE = _env_flag("REVIEWS_REQUIRE_PURCHASE", "false")
