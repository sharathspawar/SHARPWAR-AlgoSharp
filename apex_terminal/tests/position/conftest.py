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

    def __init__(self, fail: Exception | None = None, final_status: str = "COMPLETE",
                 average_price: float | None = None, message: str = ""):
        self.fail = fail
        self.final_status = final_status
        self.average_price = average_price
        self.message = message
        self.orders = []

    def place_order(self, **kw):
        self.orders.append(kw)
        if self.fail:
            raise self.fail
        return f"OID{len(self.orders)}"

    def order_history(self, order_id):
        return [{"status": "OPEN"}, {"status": self.final_status, "status_message": self.message,
                 "filled_quantity": self.orders[-1]["quantity"] if self.final_status == "COMPLETE" else 0,
                 "average_price": self.average_price}]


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
