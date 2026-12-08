"""Kill switch square-offs: market protection on every order, outcomes confirmed at Kite."""
import pytest

from app.services.kill_switch import kill_all
from app.services.oms import kite_exec

from .conftest import FakeKite

pytestmark = pytest.mark.asyncio

POSITIONS = [
    {"tradingsymbol": "INFY", "exchange": "NSE", "product": "MIS", "quantity": 10},
    {"tradingsymbol": "SBIN", "exchange": "NSE", "product": "MIS", "quantity": -25},
    {"tradingsymbol": "TCS", "exchange": "NSE", "product": "CNC", "quantity": 5},
]


async def test_every_square_off_has_market_protection():
    kite = FakeKite([], POSITIONS)
    r = await kill_all(kite)
    placed = [c[1] for c in kite.calls if c[0] == "place"]
    assert len(placed) == 3 and all(p["market_protection"] == -1 for p in placed)
    assert {p["symbol"] for p in r["squared_off"]} == {"INFY", "SBIN", "TCS"}
    assert all(p["status"] == "COMPLETE" for p in r["squared_off"])


async def test_rejected_and_unexecuted_exits_are_reported(monkeypatch):
    monkeypatch.setattr(kite_exec, "CONFIRM_TIMEOUT_S", 0.2)
    monkeypatch.setattr(kite_exec, "CONFIRM_POLL_S", 0.05)
    kite = FakeKite([], POSITIONS, final_status={"SBIN": "REJECTED", "TCS": "OPEN"})
    r = await kill_all(kite)
    assert [p["symbol"] for p in r["squared_off"]] == ["INFY"]
    assert [p["symbol"] for p in r["pending"]] == ["TCS"]
    assert r["failures"][0]["symbol"] == "SBIN" and r["failures"][0]["status"] == "REJECTED"
    assert "NOT YET EXECUTED" in r["message"] and "FAILED" in r["message"]
