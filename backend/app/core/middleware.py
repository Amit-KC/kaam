import logging
import time
import uuid

from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("app.request")

# Health checks and uptime pings would drown out real traffic in the request log.
QUIET_PATHS = frozenset({"/api/v1/health", "/api/v1/health/live"})

REQUEST_ID_HEADER = "x-request-id"


class RequestLoggingMiddleware:
    """Logs one line per request with status and duration, and echoes an X-Request-ID."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        incoming = headers.get(REQUEST_ID_HEADER.encode())
        request_id = incoming.decode()[:64] if incoming else uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id

        start = time.perf_counter()
        status_code = 500

        async def send_wrapper(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                message.setdefault("headers", []).append(
                    (REQUEST_ID_HEADER.encode(), request_id.encode())
                )
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            duration_ms = (time.perf_counter() - start) * 1000
            path = scope.get("path", "")
            if path not in QUIET_PATHS:
                level = logging.WARNING if status_code >= 500 else logging.INFO
                logger.log(
                    level,
                    "%s %s %d %.1fms rid=%s",
                    scope.get("method"),
                    path,
                    status_code,
                    duration_ms,
                    request_id,
                )
