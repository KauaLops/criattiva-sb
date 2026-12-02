"""Logs estruturados da aplicação.

Cada linha leva o identificador da requisição (request_id), que também volta ao navegador no
cabeçalho X-Request-ID. Assim um erro relatado por um cliente pode ser encontrado nos logs.

- LOG_FORMAT=json (padrão em produção): uma linha JSON por evento, pronta para ferramentas de log.
- LOG_FORMAT=text (padrão no computador local): texto legível.
- LOG_LEVEL controla o nível (padrão INFO).
"""
import json
import logging
import os
import re
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")
REQUEST_ID_RE = re.compile(r"[A-Za-z0-9._-]{8,64}")
# Atributos que todo LogRecord já tem; o que sobrar veio de extra={...} e vai como campo do log.
_STANDARD_ATTRS = set(vars(logging.LogRecord("", 0, "", 0, "", (), None))) | {"message", "asctime", "request_id"}


def new_request_id(incoming: str | None = None) -> str:
    """Reaproveita o X-Request-ID recebido de um proxy, se for seguro; senão cria um novo."""
    if incoming and REQUEST_ID_RE.fullmatch(incoming):
        return incoming
    return uuid.uuid4().hex


def current_request_id() -> str:
    return request_id_var.get()


def _extra_fields(record: logging.LogRecord) -> dict:
    return {key: value for key, value in vars(record).items() if key not in _STANDARD_ATTRS and not key.startswith("_")}


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", "-"),
            **_extra_fields(record),
        }
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False, default=str)


class TextFormatter(logging.Formatter):
    def __init__(self):
        super().__init__("%(asctime)s %(levelname)s %(name)s [%(request_id)s] %(message)s")

    def format(self, record: logging.LogRecord) -> str:
        text = super().format(record)
        fields = " ".join(f"{key}={value}" for key, value in _extra_fields(record).items())
        return f"{text} {fields}" if fields else text


def configure_logging(is_production: bool) -> None:
    """Configura o logger "criattiva" (e seus filhos). Pode ser chamada mais de uma vez."""
    log_format = os.getenv("LOG_FORMAT", "json" if is_production else "text").strip().lower()
    handler = logging.StreamHandler()
    handler.addFilter(RequestIdFilter())
    handler.setFormatter(JsonFormatter() if log_format == "json" else TextFormatter())
    logger = logging.getLogger("criattiva")
    logger.handlers = [handler]
    level = os.getenv("LOG_LEVEL", "INFO").strip().upper()
    logger.setLevel(level if level in logging.getLevelNamesMapping() else "INFO")
    logger.propagate = False
