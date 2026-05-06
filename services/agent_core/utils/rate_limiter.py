"""Rate-limiting middleware using an in-memory sliding-window counter."""

import os
import time
from collections import defaultdict
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import FastAPI, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from shared.exceptions import AppException

RATE_LIMIT_REQUESTS: int = int(os.getenv("RATE_LIMIT_REQUESTS", "100"))
RATE_LIMIT_WINDOW: int = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Sliding-window rate limiter keyed by client IP."""

    def __init__(self, app: FastAPI):
        super().__init__(app)
        self._store: dict[str, list[float]] = defaultdict(list)

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.url.path in ("/docs", "/openapi.json", "/health"):
            return await call_next(request)

        client_ip: str = request.client.host if request.client else "unknown"
        now: float = time.time()
        window_start: float = now - RATE_LIMIT_WINDOW

        # Purge old entries and count current
        timestamps = self._store[client_ip]
        timestamps[:] = [t for t in timestamps if t > window_start]

        if len(timestamps) >= RATE_LIMIT_REQUESTS:
            raise AppException(
                code="RATE_LIMIT_EXCEEDED",
                message=f"Rate limit of {RATE_LIMIT_REQUESTS} requests per {RATE_LIMIT_WINDOW}s exceeded.",
                status_code=429,
            )

        timestamps.append(now)
        return await call_next(request)
