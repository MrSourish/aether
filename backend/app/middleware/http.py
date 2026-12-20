import time
from collections import defaultdict
from uuid import uuid4

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings
from app.core.exceptions import error_response
from app.core.logging import logger


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Assigns a request_id and logs request/response timing."""

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = str(uuid4())
        request.state.request_id = request_id
        start = time.perf_counter()

        response = await call_next(request)

        elapsed_ms = (time.perf_counter() - start) * 1000
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
        logger.info(
            "%s %s -> %d (%.1fms) [%s]",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
            request_id,
        )
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple in-memory sliding-window rate limiter per client IP."""

    def __init__(self, app, max_per_minute: int | None = None) -> None:
        super().__init__(app)
        self.max_per_minute = max_per_minute or settings.AETHER_RATE_LIMIT_PER_MINUTE
        self._hits: dict[str, list[float]] = defaultdict(list)

    async def dispatch(self, request: Request, call_next) -> Response:
        if request.method == "OPTIONS":
            return await call_next(request)
        client_ip = request.client.host if request.client else "unknown"
        now = time.time()
        window_start = now - 60.0

        recent = [ts for ts in self._hits[client_ip] if ts > window_start]
        if len(recent) >= self.max_per_minute:
            return error_response(
                429,
                "RATE_LIMIT_EXCEEDED",
                "Too many requests. Please slow down.",
                request_id=getattr(request.state, "request_id", None),
            )

        recent.append(now)
        self._hits[client_ip] = recent
        return await call_next(request)
