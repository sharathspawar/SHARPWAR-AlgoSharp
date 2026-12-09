"""Exits must carry Kite's market protection and be booked only once Kite says COMPLETE."""
import time

import pytest

from app.core.dev_state import dev_state
from app.services import position_monitor as pm
from app.services.oms import kite_exec

from .conftest import FakeKite

pytestmark = pytest.mark.asyncio(loop_scope="session")


def long_trade(**kw):
    args = dict(trade_id="L1", symbol="INFY", qty=10, entry=100.0, sl=95.0, target=110.0, side="BUY")
    args.update(kw)
    return pm.register_trade(**args)


async def test_exit_uses_auto_market_protection(use_kite):
    kite = use_kite(FakeKite())
    long_trade()
    await pm.on_tick("INFY", 94.0)
    o = kite.orders[0]
    assert o["order_type"] == "MARKET"
    assert o["market_protection"] == -1        # SEBI rules: Kite rejects MARKET without it


async def test_pnl_booked_at_actual_fill(use_kite):
    use_kite(FakeKite(average_price=93.0))
    long_trade()
    await pm.on_tick("INFY", 94.0)
    assert dev_state.daily_pnl == -70.0         # (93 - 100) × 10, not the 94 trigger price


async def test_rejected_after_acceptance_is_a_failure(use_kite, monitor_env):
    kite = use_kite(FakeKite(final_status="REJECTED", message="RMS: margin exceeds"))
    long_trade()
    await pm.on_tick("INFY", 94.0)
    trade = dev_state.monitored_trades["INFY"]
    assert trade["status"] == pm.STATUS_EXIT_FAILED and "margin" in trade["exit_error"]
    assert dev_state.daily_pnl == 0.0
    assert monitor_env[-1]["type"] == "EXIT_FAILED"
    await pm.on_tick("INFY", 93.0)
    assert len(kite.orders) == 1                # not retried automatically


async def test_unconfirmed_exit_is_pending_not_booked(use_kite, monitor_env, monkeypatch):
    monkeypatch.setattr(kite_exec, "CONFIRM_TIMEOUT_S", 0.2)
    monkeypatch.setattr(kite_exec, "CONFIRM_POLL_S", 0.05)
    use_kite(FakeKite(final_status="OPEN"))
    long_trade()
    await pm.on_tick("INFY", 94.0)
    trade = dev_state.monitored_trades["INFY"]
    assert trade["status"] == pm.STATUS_EXIT_PENDING and trade["exit_order_id"] == "OID1"
    assert dev_state.daily_pnl == 0.0
    assert monitor_env[-1]["type"] == "EXIT_PENDING"


def test_static_ip_error_is_explained():
    msg = kite_exec.explain_error(RuntimeError("Order request not allowed from this IP. Register a static IP."))
    assert "static IP" in msg and "developer console" in msg


async def test_orders_are_paced_under_kite_limit():
    kite = FakeKite()
    t0 = time.monotonic()
    for _ in range(4):
        await kite_exec.place_market_exit(kite, exchange="NSE", tradingsymbol="INFY", transaction_type="SELL",
                                          quantity=1, product="MIS", tag="T")
    assert time.monotonic() - t0 >= 3 * kite_exec.MIN_SECONDS_BETWEEN_ORDERS * 0.95


def test_no_real_orders_unless_live_trading_enabled(monkeypatch):
    """The paper-only master switch: a Kite token alone must not enable real orders."""
    from app.core.config import settings
    monkeypatch.setattr(dev_state, "kite_api_key", "k")
    monkeypatch.setattr(dev_state, "kite_access_token", "t")
    monkeypatch.setattr(settings, "LIVE_TRADING_ENABLED", False)
    assert pm._kite_client() is None
    monkeypatch.setattr(settings, "LIVE_TRADING_ENABLED", True)
    assert pm._kite_client() is not None
