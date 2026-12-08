import httpx
import pytest

from app.api.routes import nse as nse_routes
from app.services.nse.client import NseDataError
from tests.nse.conftest import FakeNse
from tests.nse.test_service import stock_quote


@pytest.fixture
def api(make_service, monkeypatch):
    """The /api/v1/nse router on a bare FastAPI app (no startup pollers), backed by fake NSE servers."""
    from fastapi import FastAPI

    def _api(live: FakeNse, bhavcopy: FakeNse = FakeNse({})):
        monkeypatch.setattr(nse_routes, "nse_data", make_service(live, bhavcopy))
        app = FastAPI()
        app.include_router(nse_routes.router, prefix="/api/v1/nse")
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
    return _api


@pytest.mark.asyncio
async def test_quote_found_and_not_found(api):
    async with api(FakeNse({"cm_get_stock_quote": stock_quote})) as client:
        ok = await client.get("/api/v1/nse/quote", params={"symbol": "RELIANCE"})
        assert ok.status_code == 200 and ok.json()["ltp"] == 1331.7
        missing = await client.get("/api/v1/nse/quote", params={"symbol": "NOPE"})
        assert missing.status_code == 404


@pytest.mark.asyncio
async def test_quotes_partial_failure_is_200(api):
    async with api(FakeNse({"cm_get_stock_quote": stock_quote})) as client:
        r = await client.get("/api/v1/nse/quotes", params={"symbols": "RELIANCE, NOPE,"})
        assert r.status_code == 200
        assert [q["symbol"] for q in r.json()["quotes"]] == ["RELIANCE"]
        assert r.json()["errors"] == {"NOPE": "not found"}


@pytest.mark.asyncio
async def test_upstream_failure_is_502(api):
    def down(args):
        raise NseDataError("timeout")
    async with api(FakeNse({"cm_get_live_indices": down})) as client:
        r = await client.get("/api/v1/nse/indices")
        assert r.status_code == 502 and "NSE data unavailable" in r.json()["detail"]


@pytest.mark.asyncio
async def test_bad_movers_index_is_422(api):
    async with api(FakeNse({})) as client:
        r = await client.get("/api/v1/nse/movers", params={"index": "SENSEX"})
        assert r.status_code == 422
