"""
Offline tests for the NSE data service. They never touch the network or a database.

The parent conftest's autouse `setup_db` drops and recreates tables in Postgres;
overriding it here keeps these tests independent of a running database.
"""
import json
from typing import Any, Callable, Dict, List, Tuple

import httpx
import pytest
import pytest_asyncio


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_db():
    yield


def rpc_result(payload: Any, *, is_error: bool = False) -> Dict[str, Any]:
    return {"content": [{"type": "text", "text": json.dumps(payload)}], "isError": is_error}


class FakeNse:
    """Stands in for one NSE MCP server: maps tool name -> handler(arguments) -> payload."""

    def __init__(self, handlers: Dict[str, Callable[[Dict[str, Any]], Any]]):
        self.handlers = handlers
        self.calls: List[Tuple[str, Dict[str, Any]]] = []

    def transport(self) -> httpx.MockTransport:
        def handle(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content)
            name, args = body["params"]["name"], body["params"]["arguments"]
            self.calls.append((name, args))
            payload = self.handlers[name](args)
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": body["id"], "result": rpc_result(payload)})
        return httpx.MockTransport(handle)


@pytest.fixture
def make_service():
    from app.services.nse.client import NseMcpClient
    from app.services.nse.service import NseDataService

    def _make(live: FakeNse, bhavcopy: FakeNse) -> NseDataService:
        return NseDataService(
            live=NseMcpClient("http://live.test/mcp", transport=live.transport()),
            bhavcopy=NseMcpClient("http://bhav.test/mcp", transport=bhavcopy.transport()),
        )
    return _make
