import json
import logging
import time
import uuid
from datetime import datetime

from starlette.types import ASGIApp, Message, Receive, Scope, Send

access_logger = logging.getLogger("app.access")
if not access_logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    access_logger.addHandler(_handler)
    access_logger.setLevel(logging.INFO)
    access_logger.propagate = False


def _log_access(scope: Scope, request_id: str, status_code: int, duration_ms: float, level: str = "info") -> None:
    access_logger.info(
        json.dumps(
            {
                "timestamp": datetime.now().isoformat(timespec="milliseconds"),
                "level": level,
                "request_id": request_id,
                "method": scope.get("method", "-"),
                "path": scope.get("path", "-"),
                "status": status_code,
                "duration_ms": duration_ms,
            },
            ensure_ascii=False,
        )
    )


class RequestContextMiddleware:
    """Pure ASGI: пробрасывает/генерирует X-Request-ID и пишет JSON access-лог.

    BaseHTTPMiddleware не используется сознательно — он ломает asyncpg-пул
    под TestClient ("attached to a different loop").
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        raw_id = next((v for k, v in scope.get("headers") or [] if k == b"x-request-id"), b"")
        request_id = raw_id.decode("latin-1") or uuid.uuid4().hex[:12]
        started = time.perf_counter()
        status_code = 500

        async def send_with_request_id(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                headers = list(message.get("headers") or [])
                headers.append((b"x-request-id", request_id.encode("latin-1")))
                message["headers"] = headers
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        except Exception:
            _log_access(scope, request_id, 500, (time.perf_counter() - started) * 1000, level="error")
            raise
        _log_access(scope, request_id, status_code, round((time.perf_counter() - started) * 1000, 2))
