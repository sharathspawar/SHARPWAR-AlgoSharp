import httpx
import pytest
import pytest_asyncio

from app.core.dev_state import dev_state

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def client():
    from app.main import app  # lazy: importing app pulls in smartapi (see tests/conftest.py)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def test_open_short_position(client):
    r = await client.post("/position/open", json=dict(symbol="SBIN", qty=5, entry=800, sl=810, target=780, side="SELL", product="MIS"))
    assert r.status_code == 200
    assert dev_state.monitored_trades["SBIN"]["side"] == "SELL"


@pytest.mark.parametrize("body", [
    dict(symbol="SBIN", qty=5, entry=800, sl=790, target=780, side="SELL"),
    dict(symbol="SBIN", qty=5, entry=800, sl=810, target=820),
    dict(symbol="SBIN", entry=800, sl=790, target=820),
    dict(symbol="SBIN", qty="five", entry=800, sl=790, target=820),
])
async def test_open_rejects_bad_body(client, body):
    r = await client.post("/position/open", json=body)
    assert r.status_code == 422, r.text
    assert dev_state.monitored_trades == {}


async def test_open_duplicate_is_422(client):
    body = dict(symbol="SBIN", qty=5, entry=800, sl=790, target=820)
    assert (await client.post("/position/open", json=body)).status_code == 200
    assert (await client.post("/position/open", json=body)).status_code == 422
