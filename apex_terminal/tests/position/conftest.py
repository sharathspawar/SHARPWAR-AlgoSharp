"""Offline tests for the position monitor: no database, no broker, no network."""
import pytest
import pytest_asyncio

from app.core.config import settings
from app.core.dev_state import dev_state
from app.services import position_monitor as pm


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_db():
    yield


class FakeKite:
    VARIETY_REGULAR = "regular"
    ORDER_TYPE_MARKET = "MARKET"

    def __init__(self, fail: Exception | None = None):
        self.fail = fail
        self.orders = []

    def place_order(self, **kw):
        self.orders.append(kw)
        if self.fail:
            raise self.fail
        return f"OID{len(self.orders)}"


@pytest.fixture(autouse=True)
def monitor_env(tmp_path, monkeypatch):
    """Clean monitor state, a temp trade log, and captured broadcasts."""
    dev_state.monitored_trades.clear()
    dev_state.daily_pnl = 0.0
    monkeypatch.setattr(settings, "TRADE_LOG_PATH", str(tmp_path / "logs" / "trade.log"))
    events = []

    async def capture(event):
        events.append(event)

    monkeypatch.setattr(pm.ws_manager, "broadcast_trade_event", capture)
    yield events
    dev_state.monitored_trades.clear()
    dev_state.daily_pnl = 0.0


@pytest.fixture
def use_kite(monkeypatch):
    def _install(kite):
        monkeypatch.setattr(pm, "_kite_client", lambda: kite)
        return kite
    return _install
