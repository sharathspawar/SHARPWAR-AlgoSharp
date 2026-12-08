import json

import httpx
import pytest

from app.services.nse.client import NseDataError, NseMcpClient, NseNotFound, TTLCache
from tests.nse.conftest import rpc_result


def client_for(handler) -> NseMcpClient:
    return NseMcpClient("http://nse.test/mcp", transport=httpx.MockTransport(handler))


@pytest.mark.asyncio
async def test_plain_json_result_is_decoded():
    def handler(request):
        body = json.loads(request.content)
        assert body["method"] == "tools/call"
        assert body["params"] == {"name": "cm_get_stock_quote", "arguments": {"symbol": "TCS"}}
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": body["id"], "result": rpc_result({"ok": 1})})
    assert await client_for(handler).call_tool("cm_get_stock_quote", {"symbol": "TCS"}) == {"ok": 1}


@pytest.mark.asyncio
async def test_event_stream_result_is_decoded():
    def handler(request):
        rid = json.loads(request.content)["id"]
        msg = json.dumps({"jsonrpc": "2.0", "id": rid, "result": rpc_result({"ok": 2})})
        return httpx.Response(200, text=f"event: message\ndata: {msg}\n\n",
                              headers={"content-type": "text/event-stream"})
    assert await client_for(handler).call_tool("x", {}) == {"ok": 2}


@pytest.mark.asyncio
async def test_not_found_payload_raises_not_found():
    def handler(request):
        rid = json.loads(request.content)["id"]
        payload = {"error": "Symbol not found: ZZZ", "hint": "Use search_symbols"}
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": rid, "result": rpc_result(payload)})
    with pytest.raises(NseNotFound):
        await client_for(handler).call_tool("get_stock_history", {})


@pytest.mark.asyncio
@pytest.mark.parametrize("response", [
    httpx.Response(500, text="boom"),
    httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "error": {"code": -32602, "message": "Unknown tool"}}),
    httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": rpc_result("bad", is_error=True)}),
    httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": {"content": [{"type": "text", "text": "not json"}]}}),
])
async def test_failures_raise_data_error(response):
    err = await _raises(client_for(lambda request: response).call_tool("x", {}))
    assert type(err) is NseDataError


@pytest.mark.asyncio
async def test_network_error_raises_data_error():
    def handler(request):
        raise httpx.ConnectError("down")
    err = await _raises(client_for(handler).call_tool("x", {}))
    assert type(err) is NseDataError


async def _raises(coro):
    try:
        await coro
    except Exception as exc:  # noqa: BLE001
        return exc
    raise AssertionError("expected an exception")


@pytest.mark.asyncio
async def test_cache_dedupes_concurrent_fetches_and_caches_not_found():
    import asyncio
    cache = TTLCache()
    calls = 0

    async def fetch():
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.01)
        return calls

    results = await asyncio.gather(*(cache.get_or_fetch(("k",), 60, fetch) for _ in range(5)))
    assert results == [1] * 5 and calls == 1

    misses = 0

    async def missing():
        nonlocal misses
        misses += 1
        raise NseNotFound("nope")

    for _ in range(3):
        with pytest.raises(NseNotFound):
            await cache.get_or_fetch(("missing",), 60, missing)
    assert misses == 1


@pytest.mark.asyncio
async def test_cache_does_not_keep_transient_errors():
    cache = TTLCache()
    attempts = 0

    async def flaky():
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise NseDataError("timeout")
        return "ok"

    with pytest.raises(NseDataError):
        await cache.get_or_fetch(("f",), 60, flaky)
    assert await cache.get_or_fetch(("f",), 60, flaky) == "ok"
