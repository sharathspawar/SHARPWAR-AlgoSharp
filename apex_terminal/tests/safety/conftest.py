"""Offline tests for the kill switch, risk gate and origin guard. No DB, broker or network."""
import httpx
import pytest
import pytest_asyncio

from app.core.dev_state import dev_state


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_db():
    yield


@pytest.fixture(autouse=True)
def clean_state():
    def reset():
        dev_state.trading_halted = False
        dev_state.halt_reason = None
        dev_state.last_kill_report = None
        dev_state.monitored_trades.clear()
        dev_state.positions.clear()
    reset()
    yield
    reset()


class FakeKite:
    def __init__(self, orders=(), positions=(), fail_cancel=(), fail_place=(), fail_list=False,
                 final_status=None):
        self._orders = list(orders)
        self._positions = list(positions)
        self.fail_cancel = set(fail_cancel)
        self.fail_place = set(fail_place)
        self.fail_list = fail_list
        self.final_status = final_status or {}   # tradingsymbol -> final status (default COMPLETE)
        self.placed = {}                          # order_id -> tradingsymbol
        self.calls = []

    def orders(self):
        self.calls.append(("orders",))
        if self.fail_list:
            raise RuntimeError("token expired")
        return self._orders

    def positions(self):
        self.calls.append(("positions",))
        return {"net": self._positions, "day": []}

    def cancel_order(self, variety, order_id, parent_order_id=None):
        self.calls.append(("cancel", order_id))
        if order_id in self.fail_cancel:
            raise RuntimeError("already complete")
        return order_id

    def place_order(self, **kw):
        self.calls.append(("place", kw))
        if kw["tradingsymbol"] in self.fail_place:
            raise RuntimeError("freeze quantity exceeded")
        oid = f"K{len(self.calls)}"
        self.placed[oid] = kw["tradingsymbol"]
        return oid

    def order_history(self, order_id):
        status = self.final_status.get(self.placed.get(order_id), "COMPLETE")
        return [{"status": status, "status_message": "" if status == "COMPLETE" else "RMS: rejected",
                 "filled_quantity": 0, "average_price": 100.0}]


@pytest_asyncio.fixture
async def client():
    from app.main import app  # lazy: see tests/conftest.py
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        yield c
