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
PUBLIC_DIR = ROOT / "public"
UPLOAD_DIR = ROOT / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
if IS_PRODUCTION and len(os.getenv("SESSION_SECRET", "")) < 32:
    raise RuntimeError("Configure SESSION_SECRET com pelo menos 32 caracteres em produção.")
