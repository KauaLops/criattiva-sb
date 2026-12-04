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
# Avaliação de produto só para quem já comprou e pagou. Fica desligado enquanto a loja não está no ar,
# para qualquer cliente com conta poder testar. Quando a loja for ao ar, use REVIEWS_REQUIRE_PURCHASE=true.
# Enquanto o cartão não está pronto, a loja mostra a opção como "em manutenção" e não aceita pedidos com ele.
# Para liberar o cartão de novo, use CARD_PAYMENTS_MAINTENANCE=false.
CARD_PAYMENTS_MAINTENANCE = os.getenv("CARD_PAYMENTS_MAINTENANCE", "true").strip().lower() in {"1", "true", "sim", "yes", "on"}
REVIEWS_REQUIRE_PURCHASE = os.getenv("REVIEWS_REQUIRE_PURCHASE", "false").strip().lower() in {"1", "true", "sim", "yes", "on"}
