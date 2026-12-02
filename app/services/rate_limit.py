import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from ..core.constants import RATE_WINDOWS

# Contagem em memória: vale por processo. Com vários workers ou servidores, cada um conta separado.
# Atrás de proxy reverso, configure o Uvicorn para confiar no proxy (veja o README),
# senão todos os clientes aparecem com o IP do proxy e dividem o mesmo limite.
_rate_lock = threading.Lock()
_rate_hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)
_CLEANUP_EVERY = 1000
_calls = 0


def _purge_expired(now: float) -> None:
    for key in list(_rate_hits):
        _limit, window = RATE_WINDOWS[key[0]]
        hits = _rate_hits[key]
        while hits and now - hits[0] >= window:
            hits.popleft()
        if not hits:
            del _rate_hits[key]


def rate_check(request: Request, scope: str) -> None:
    global _calls
    limit, window = RATE_WINDOWS[scope]
    host = request.client.host if request.client else "unknown"
    key = (scope, host)
    now = time.monotonic()
    with _rate_lock:
        _calls += 1
        if _calls % _CLEANUP_EVERY == 0:
            _purge_expired(now)
        hits = _rate_hits[key]
        while hits and now - hits[0] >= window:
            hits.popleft()
        if len(hits) >= limit:
            raise HTTPException(status_code=429, detail="Muitas tentativas. Aguarde um pouco e tente novamente.")
        hits.append(now)
