"""In-process fixed-window rate limiter (NFR-010).

Sufficient for the single-instance demo; swap for Redis when scaling out.
"""
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from .config import settings

_hits: dict[str, deque[float]] = defaultdict(deque)


def rate_limit(request: Request) -> None:
    key = request.client.host if request.client else "unknown"
    now = time.monotonic()
    window = _hits[key]
    while window and now - window[0] > 60:
        window.popleft()
    if len(window) >= settings.assistant_rate_limit_per_minute:
        retry = int(60 - (now - window[0])) + 1
        raise HTTPException(status_code=429,
                            detail={"code": "rate_limited",
                                    "message": "Too many assistant requests. Try again shortly.",
                                    "retry_hint": f"Retry in {retry} seconds."})
    window.append(now)
