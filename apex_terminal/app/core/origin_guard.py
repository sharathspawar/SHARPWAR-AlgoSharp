"""
Refuse browser requests from origins that are not the Apex frontend.

CORS alone does not protect this API: a page on any website can send a "simple"
cross-site POST (e.g. Content-Type text/plain, which `await request.json()` still
parses) without a preflight, and the browser delivers it, only hiding the response.
That was enough to fire /order/killall, /order/place or /kite/token from any open tab.

Browsers always send an Origin header on cross-site POSTs and on WebSocket
handshakes, so: if Origin is present and not allowed, refuse with 403 (HTTP) or
close the handshake (WebSocket). Requests without Origin (curl, the Kite MCP /
Gemini agent posting /trade-event, server-to-server) are not browser cross-site
requests and pass through.

This is not user authentication; it stops other websites driving the API.
"""
from typing import Iterable

from starlette.types import ASGIApp, Receive, Scope, Send

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class OriginGuard:
    def __init__(self, app: ASGIApp, allowed_origins: Iterable[str]):
        self.app = app
        self.allowed = {o.rstrip("/") for o in allowed_origins}

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] in ("http", "websocket"):
            origin = None
            for k, v in scope.get("headers", []):
                if k == b"origin":
                    origin = v.decode("latin-1").rstrip("/")
                    break
            checked = scope["type"] == "websocket" or scope.get("method", "GET") not in SAFE_METHODS
            if checked and origin is not None and origin not in self.allowed:
                if scope["type"] == "websocket":
                    await send({"type": "websocket.close", "code": 1008})
                    return
                body = b'{"detail":"origin not allowed"}'
                await send({"type": "http.response.start", "status": 403,
                            "headers": [(b"content-type", b"application/json"),
                                        (b"content-length", str(len(body)).encode())]})
                await send({"type": "http.response.body", "body": body})
                return
        await self.app(scope, receive, send)
