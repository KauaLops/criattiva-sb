import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from ..core.constants import RATE_WINDOWS

_rate_lock = threading.Lock()
_rate_hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)


def rate_check(request: Request, scope: str) -> None:
    limit, window = RATE_WINDOWS[scope]
    host = request.client.host if request.client else "unknown"
    key = (scope, host)
    now = time.monotonic()
    with _rate_lock:
        hits = _rate_hits[key]
        while hits and now - hits[0] >= window:
            hits.popleft()
        if len(hits) >= limit:
            raise HTTPException(status_code=429, detail="Muitas tentativas. Aguarde um pouco e tente novamente.")
        hits.append(now)
