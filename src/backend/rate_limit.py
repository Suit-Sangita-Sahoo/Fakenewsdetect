import asyncio
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

from .config import Settings


class InMemoryRateLimiter:
    """Small single-process limiter; production multi-instance deployments need shared storage."""

    def __init__(self) -> None:
        self._hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()

    async def check(self, request: Request, action: str, limit: int, settings: Settings) -> None:
        # Only middleware that has authenticated the Vercel-to-Render secret may
        # set this value from Vercel's overwritten X-Forwarded-For header.
        ip = request.scope.get("trusted_client_ip") or (request.client.host if request.client else "unknown")
        key = (action, ip)
        now = time.monotonic()
        async with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= now - settings.auth_rate_limit_window_seconds:
                bucket.popleft()
            if len(bucket) >= limit:
                raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many requests")
            bucket.append(now)
