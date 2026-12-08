"""Offline tests for Angel intraday data. A fake SmartConnect stands in for Angel."""
import httpx
import pytest
import pytest_asyncio

from app.core.dev_state import dev_state
from app.services.data_ingestion import intraday as intraday_mod
from app.services.data_ingestion.angel_feed import angel_feed
from app.services.nse.client import TTLCache

# Rows in the shape of Angel's OpenAPIScripMaster.json.
SCRIP_MASTER = [
    {"token": "3045", "symbol": "SBIN-EQ", "name": "SBIN", "exch_seg": "NSE", "instrumenttype": ""},
    {"token": "2885", "symbol": "RELIANCE-EQ", "name": "RELIANCE", "exch_seg": "NSE", "instrumenttype": ""},
    {"token": "9999", "symbol": "ODDCO-BE", "name": "ODDCO", "exch_seg": "NSE", "instrumenttype": ""},
    {"token": "99926000", "symbol": "Nifty 50", "name": "NIFTY", "exch_seg": "NSE", "instrumenttype": "AMXIDX"},
    {"token": "99926009", "symbol": "Nifty Bank", "name": "BANKNIFTY", "exch_seg": "NSE", "instrumenttype": "AMXIDX"},
    {"token": "500112", "symbol": "SBIN", "name": "SBIN", "exch_seg": "BSE", "instrumenttype": ""},
    {"token": "35001", "symbol": "SBIN26DECFUT", "name": "SBIN", "exch_seg": "NFO", "instrumenttype": "FUTSTK"},
]


class FakeSmart:
    def __init__(self, response=None):
        self.response = response if response is not None else {"status": True, "data": [
            ["2026-12-08T09:15:00+05:30", 800.0, 802.5, 799.0, 801.0, 12000],
            ["2026-12-08T09:16:00+05:30", 801.0, 803.0, 800.5, 802.0, 9000],
        ]}
        self.calls = []

    def getCandleData(self, params):
        self.calls.append(params)
        return self.response


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_db():
    yield


@pytest.fixture(autouse=True)
def angel_state(monkeypatch):
    monkeypatch.setattr(intraday_mod, "_cache", TTLCache())
    angel_feed.load_instruments(SCRIP_MASTER)
    saved = (angel_feed._smart, angel_feed.auth_token, dev_state.angel_authenticated)
    angel_feed._smart, angel_feed.auth_token = None, None
    dev_state.angel_authenticated = False
    yield
    angel_feed._smart, angel_feed.auth_token, dev_state.angel_authenticated = saved


@pytest.fixture
def logged_in():
    def _login(smart=None):
        smart = smart or FakeSmart()
        angel_feed._smart, angel_feed.auth_token = smart, "jwt"
        dev_state.angel_authenticated = True
        return smart
    return _login


@pytest_asyncio.fixture
async def client():
    from app.main import app
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        yield c
