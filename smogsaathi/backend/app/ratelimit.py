"""In-process fixed-window rate limiter (NFR-010).

Separate per-IP and per-user (X-Client-Id) buckets. Sufficient for the
single-instance demo; serverless instances each keep their own buckets, so use
Redis (e.g. Upstash) for strict global limits in production.
"""

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from .config import settings

_hits: dict[str, deque[float]] = defaultdict(deque)
WINDOW_SECONDS = 60


def _client_ip(request: Request) -> str:
    # Vercel and the compose nginx proxy set X-Forwarded-For; first hop is the
    # real client. Direct connections fall back to the socket peer.
    """Return the first forwarded client IP or the direct socket peer."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _check(key: str, limit: int) -> None:
    """Record a hit in one fixed-window bucket or raise a 429 response."""
    now = time.monotonic()
    window = _hits[key]
    while window and now - window[0] > WINDOW_SECONDS:
        window.popleft()
    if len(window) >= limit:
        retry = int(WINDOW_SECONDS - (now - window[0])) + 1
        raise HTTPException(
            status_code=429,
            detail={
                "code": "rate_limited",
                "message": "Too many assistant requests. Try again shortly.",
                "retry_hint": f"Retry in {retry} seconds.",
            },
        )
    window.append(now)


def rate_limit(request: Request) -> None:
    """Apply per-IP and optional per-client assistant request limits."""
    limit = settings.assistant_rate_limit_per_minute
    _check(f"ip:{_client_ip(request)}", limit)
    client_id = request.headers.get("x-client-id")
    if client_id:
        _check(f"user:{client_id}", limit)
