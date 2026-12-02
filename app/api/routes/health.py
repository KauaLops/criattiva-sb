import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from ...db import pool

router = APIRouter(tags=["Saúde"])
LOG = logging.getLogger("criattiva.health")


@router.get("/health", summary="Processo da API está no ar")
def health():
    """Indica que o processo da API está respondendo."""
    return {"status": "ok"}


@router.get("/ready", summary="API pronta (banco de dados acessível)")
def readiness():
    """Confirma que a API consegue acessar o banco antes de receber tráfego."""
    try:
        with pool.connection(timeout=1) as connection:
            connection.execute("SELECT 1")
    except Exception:
        LOG.warning("A verificação de prontidão não conseguiu acessar o banco de dados.")
        return JSONResponse(
            status_code=503,
            content={"status": "unavailable", "database": "unavailable"},
        )

    return {"status": "ok", "database": "ok"}
