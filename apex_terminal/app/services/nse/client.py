"""
Thin client for NSE's public MCP servers (Streamable HTTP, JSON-RPC 2.0).

NSE runs two servers, both free and unauthenticated:
  - CM Market Live  (https://mcp.nseindia.in/cmmkt/mcp): delayed live quotes,
    indices and gainers/losers (refreshed every 1-5 minutes).
  - Bhavcopy        (https://mcp.nseindia.in/bhavcopy/cm/mcp): end-of-day OHLCV
    history (2-year window).

NSE's terms: information and research only. Not for real-time trading,
commercial deployment or AI training. Never drive order decisions from this data.

The servers are stateless: a bare `tools/call` works without `initialize`.
"""
from __future__ import annotations

import asyncio
import itertools
import json
import time
from typing import Any, Awaitable, Callable, Dict, Optional, Tuple

import httpx
import structlog

logger = structlog.get_logger()


class NseDataError(Exception):
    """NSE could not be reached or returned something unusable."""


class NseNotFound(NseDataError):
    """NSE answered, but the symbol / index does not exist."""


class NseMcpClient:
    """Calls one tool on one NSE MCP server and returns the decoded JSON payload."""

    def __init__(
        self,
        url: str,
        *,
        timeout: float = 15.0,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self.url = url
        self._timeout = timeout
        self._transport = transport
        self._client: Optional[httpx.AsyncClient] = None
        self._ids = itertools.count(1)

    def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=self._timeout,
                transport=self._transport,
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json, text/event-stream",
                },
            )
        return self._client

    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> Any:
        request_id = next(self._ids)
        payload = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
        try:
            resp = await self._http().post(self.url, json=payload)
        except httpx.HTTPError as exc:
            raise NseDataError(f"{name}: request failed ({exc.__class__.__name__})") from exc
        if resp.status_code != 200:
            raise NseDataError(f"{name}: HTTP {resp.status_code}")

        message = _decode_rpc_message(resp, request_id)
        if "error" in message:
            raise NseDataError(f"{name}: {message['error'].get('message', 'JSON-RPC error')}")

        result = message.get("result") or {}
        text = "".join(
            part.get("text", "")
            for part in result.get("content", [])
            if part.get("type") == "text"
        )
        if result.get("isError"):
            raise NseDataError(f"{name}: {text[:200] or 'tool error'}")
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise NseDataError(f"{name}: response is not JSON") from exc

        # NSE reports "not found" inside a successful result: {"error": "...", "hint": "..."}
        if isinstance(data, dict) and "error" in data and set(data) <= {"error", "hint"}:
            raise NseNotFound(str(data["error"]))
        return data

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None


def _decode_rpc_message(resp: httpx.Response, request_id: int) -> Dict[str, Any]:
    """The server may answer with plain JSON or a single-message SSE stream."""
    content_type = resp.headers.get("content-type", "")
    if "text/event-stream" not in content_type:
        try:
            return resp.json()
        except ValueError as exc:
            raise NseDataError("response is not JSON") from exc

    for line in resp.text.splitlines():
        if not line.startswith("data:"):
            continue
        try:
            msg = json.loads(line[5:].strip())
        except json.JSONDecodeError:
            continue
        if isinstance(msg, dict) and msg.get("id") == request_id:
            return msg
    raise NseDataError("no JSON-RPC response in event stream")


class TTLCache:
    """
    Small in-process cache with per-entry TTL and in-flight de-duplication, so
    several screens asking for the same quote at once cause one NSE request.
    "Not found" answers are cached too (negative caching).
    """

    def __init__(self, max_entries: int = 5000) -> None:
        self._store: Dict[Tuple, Tuple[float, Any, Optional[Exception]]] = {}
        self._inflight: Dict[Tuple, asyncio.Future] = {}
        self._max_entries = max_entries

    async def get_or_fetch(
        self,
        key: Tuple,
        ttl: float,
        fetch: Callable[[], Awaitable[Any]],
        negative_ttl: float = 300.0,
    ) -> Any:
        now = time.monotonic()
        hit = self._store.get(key)
        if hit and hit[0] > now:
            if hit[2] is not None:
                raise hit[2]
            return hit[1]

        pending = self._inflight.get(key)
        if pending is not None:
            return await asyncio.shield(pending)

        future = asyncio.ensure_future(fetch())
        self._inflight[key] = future
        try:
            # shield: if this caller disconnects, the fetch still completes for the others
            value = await asyncio.shield(future)
        except NseNotFound as exc:
            self._put(key, now + negative_ttl, None, exc)
            raise
        finally:
            self._inflight.pop(key, None)
        self._put(key, now + ttl, value, None)
        return value

    def _put(self, key: Tuple, expires: float, value: Any, error: Optional[Exception]) -> None:
        if len(self._store) >= self._max_entries:
            now = time.monotonic()
            for k in [k for k, v in self._store.items() if v[0] <= now]:
                del self._store[k]
            if len(self._store) >= self._max_entries:
                self._store.clear()
        self._store[key] = (expires, value, error)

    def clear(self) -> None:
        self._store.clear()
