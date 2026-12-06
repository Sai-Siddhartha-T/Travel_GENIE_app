"""Request correlation and structured access logging."""

import logging
import time
from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

logger = logging.getLogger("travel_genie.request")


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Attach a correlation ID to every request and log its outcome."""

    async def dispatch(self, request: Request, call_next):
        candidate = request.headers.get("X-Request-ID")
        if candidate and len(candidate) <= 128 and all(
            char.isalnum() or char in "-_.:" for char in candidate
        ):
            request_id = candidate
        else:
            request_id = str(uuid4())
        request.state.request_id = request_id
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception(
                "request_failed",
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                },
            )
            raise
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request_completed",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response
