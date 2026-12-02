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
