from __future__ import annotations

import hmac
import json
from typing import Callable

from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import get_settings


class MCPBearerAuthMiddleware:
    """ASGI middleware enforcing constant-time Bearer token auth on /mcp.

    Fails closed:
    - If MCP_BEARER_TOKEN is missing or still a placeholder -> 503 Service Unavailable.
    - If Authorization header is missing, malformed, or does not match -> 401 Unauthorized.
    - Never logs, echoes, or reveals expected token values.
    """

    def __init__(
        self,
        app: ASGIApp,
        token_provider: Callable[[], str] | None = None,
    ) -> None:
        self.app = app
        self._token_provider = token_provider or (lambda: get_settings().MCP_BEARER_TOKEN)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        expected = (self._token_provider() or "").strip()
        if not expected or "REPLACE_WITH" in expected or len(expected) < 16:
            await self._send_json_error(
                send,
                status_code=503,
                code="MCP_AUTH_NOT_CONFIGURED",
                message="MCP server authentication is not configured.",
            )
            return

        headers = dict(scope.get("headers") or [])
        raw_auth = headers.get(b"authorization", b"").decode("latin-1").strip()
        if not raw_auth.lower().startswith("bearer "):
            await self._send_json_error(
                send,
                status_code=401,
                code="MCP_UNAUTHORIZED",
                message="Missing or invalid Authorization Bearer token.",
                www_authenticate='Bearer realm="SpendPilot MCP"',
            )
            return

        supplied = raw_auth[7:].strip()
        if not supplied or not hmac.compare_digest(supplied, expected):
            await self._send_json_error(
                send,
                status_code=401,
                code="MCP_UNAUTHORIZED",
                message="Invalid MCP Bearer token.",
                www_authenticate='Bearer realm="SpendPilot MCP", error="invalid_token"',
            )
            return

        await self.app(scope, receive, send)

    @staticmethod
    async def _send_json_error(
        send: Send,
        *,
        status_code: int,
        code: str,
        message: str,
        www_authenticate: str | None = None,
    ) -> None:
        body = json.dumps({"error": {"code": code, "message": message}}).encode("utf-8")
        headers = [
            (b"content-type", b"application/json"),
            (b"content-length", str(len(body)).encode("ascii")),
        ]
        if www_authenticate:
            headers.append((b"www-authenticate", www_authenticate.encode("latin-1")))
        await send(
            {
                "type": "http.response.start",
                "status": status_code,
                "headers": headers,
            }
        )
        await send({"type": "http.response.body", "body": body})
