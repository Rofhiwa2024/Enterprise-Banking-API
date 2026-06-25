import time
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.utils.logger import logger


class LoggingMiddleware(BaseHTTPMiddleware):
    """Log request and response metadata for observability."""

    async def dispatch(self, request: Request, call_next) -> Response:
        start_time = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        logger.info(
            "%s %s completed in %.2fms with status %s",
            request.method,
            request.url.path,
            duration_ms,
            response.status_code,
        )
        return response
