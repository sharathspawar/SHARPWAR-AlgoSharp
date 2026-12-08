import pytest

from app.core.dev_state import dev_state
from app.services.kill_switch import kill_all, resume_trading

from .conftest import FakeKite

pytestmark = pytest.mark.asyncio

ORDERS = [
    {"order_id": "O1", "status": "OPEN", "variety": "regular", "tradingsymbol": "INFY"},
    {"order_id": "O2", "status": "TRIGGER PENDING", "variety": "regular", "tradingsymbol": "SBIN"},
    {"order_id": "O3", "status": "COMPLETE", "variety": "regular", "tradingsymbol": "TCS"},
    {"order_id": "O4", "status": "REJECTED", "variety": "regular", "tradingsymbol": "TCS"},
]
POSITIONS = [
    {"tradingsymbol": "INFY", "exchange": "NSE", "product": "MIS", "quantity": 10},
    {"tradingsymbol": "SBIN", "exchange": "NSE", "product": "MIS", "quantity": -25},
    {"tradingsymbol": "NIFTY26DEC25000CE", "exchange": "NFO", "product": "NRML", "quantity": 75},
    {"tradingsymbol": "TCS", "exchange": "NSE", "product": "CNC", "quantity": 0},
]


async def test_cancels_pending_then_squares_off_each_position():
    kite = FakeKite(ORDERS, POSITIONS)
    dev_state.monitored_trades["INFY"] = {"trade_id": "T1"}
    r = await kill_all(kite)

    assert dev_state.trading_halted is True
    assert r["monitoring_stopped"] == ["INFY"] and dev_state.monitored_trades == {}
    assert [c["order_id"] for c in r["cancelled"]] == ["O1", "O2"]
    # cancels happen before any square-off order
    kinds = [c[0] for c in kite.calls]
    assert kinds.index("place") > max(i for i, k in enumerate(kinds) if k == "cancel")

    placed = {p["symbol"]: p for p in r["squared_off"]}
    assert set(placed) == {"INFY", "SBIN", "NIFTY26DEC25000CE"}
    assert placed["INFY"]["side"] == "SELL" and placed["INFY"]["qty"] == 10
    assert placed["SBIN"]["side"] == "BUY" and placed["SBIN"]["qty"] == 25
    opt = next(c[1] for c in kite.calls if c[0] == "place" and c[1]["tradingsymbol"] == "NIFTY26DEC25000CE")
    assert opt["exchange"] == "NFO" and opt["product"] == "NRML" and opt["order_type"] == "MARKET"
    assert r["failures"] == []


async def test_one_failure_does_not_stop_the_rest():
    kite = FakeKite(ORDERS, POSITIONS, fail_cancel={"O1"}, fail_place={"INFY"})
    r = await kill_all(kite)
    assert [c["order_id"] for c in r["cancelled"]] == ["O2"]
    assert {p["symbol"] for p in r["squared_off"]} == {"SBIN", "NIFTY26DEC25000CE"}
    steps = {(f["step"], f.get("order_id") or f.get("symbol")) for f in r["failures"]}
    assert steps == {("cancel", "O1"), ("square_off", "INFY")}
    assert "FAILED" in r["message"]


async def test_orders_listing_failure_still_squares_off():
    r = await kill_all(FakeKite(ORDERS, POSITIONS, fail_list=True))
    assert r["failures"][0]["step"] == "list_orders"
    assert len(r["squared_off"]) == 3


async def test_without_broker_only_halts():
    dev_state.positions.append({"symbol": "X"})
    r = await kill_all(None)
    assert r["broker_connected"] is False and dev_state.trading_halted
    assert "No broker connected" in r["message"]
    assert dev_state.positions == []


async def test_resume():
    await kill_all(None)
    resume_trading()
    assert dev_state.trading_halted is False
