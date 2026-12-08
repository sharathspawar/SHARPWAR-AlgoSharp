import pytest

from app.core.config import settings
from app.core.dev_state import dev_state
from app.services import position_monitor as pm

from .conftest import FakeKite

pytestmark = pytest.mark.asyncio(loop_scope="session")


def long_trade(**kw):
    args = dict(trade_id="L1", symbol="INFY", qty=10, entry=100.0, sl=95.0, target=110.0, side="BUY")
    args.update(kw)
    return pm.register_trade(**args)


def short_trade(**kw):
    args = dict(trade_id="S1", symbol="INFY", qty=10, entry=100.0, sl=105.0, target=90.0, side="SELL")
    args.update(kw)
    return pm.register_trade(**args)


# ---- exit direction -----------------------------------------------------------

@pytest.mark.parametrize("ltp,reason", [(95.0, "SL_HIT"), (94.0, "SL_HIT"), (110.0, "TARGET_HIT"), (100.0, None), (96.0, None)])
def test_long_exit_reason(ltp, reason):
    assert pm.exit_reason(long_trade(), ltp) == reason


@pytest.mark.parametrize("ltp,reason", [(105.0, "SL_HIT"), (106.0, "SL_HIT"), (90.0, "TARGET_HIT"), (100.0, None), (95.0, None)])
def test_short_exit_reason(ltp, reason):
    # Before the fix a short was checked like a long: any price below sl (i.e. at entry) fired "SL_HIT".
    assert pm.exit_reason(short_trade(), ltp) == reason


async def test_short_does_not_exit_at_entry(use_kite):
    kite = use_kite(FakeKite())
    short_trade()
    await pm.on_tick("INFY", 100.0)
    assert kite.orders == []
    assert dev_state.monitored_trades["INFY"]["status"] == pm.STATUS_ACTIVE


async def test_short_sl_buys_to_cover_with_trade_product(use_kite, monitor_env):
    kite = use_kite(FakeKite())
    short_trade(exchange="NSE", product="CNC")
    await pm.on_tick("INFY", 106.0)
    assert len(kite.orders) == 1
    order = kite.orders[0]
    assert order["transaction_type"] == "BUY"
    assert order["product"] == "CNC"
    assert order["quantity"] == 10
    assert "INFY" not in dev_state.monitored_trades
    assert dev_state.daily_pnl == -60.0  # short from 100, covered at 106
    assert monitor_env[-1]["type"] == "EXIT" and monitor_env[-1]["exit_side"] == "BUY"


async def test_long_target_sells(use_kite):
    kite = use_kite(FakeKite())
    long_trade()
    await pm.on_tick("INFY", 111.0)
    assert kite.orders[0]["transaction_type"] == "SELL"
    assert kite.orders[0]["product"] == "MIS"
    assert dev_state.daily_pnl == 110.0


async def test_exit_fires_once(use_kite):
    kite = use_kite(FakeKite())
    long_trade()
    await pm.on_tick("INFY", 94.0)
    await pm.on_tick("INFY", 93.0)
    assert len(kite.orders) == 1


# ---- broker failure -----------------------------------------------------------

async def test_failed_exit_stays_visible_and_is_not_retried(use_kite, monitor_env):
    kite = use_kite(FakeKite(fail=RuntimeError("RMS: margin")))
    long_trade()
    await pm.on_tick("INFY", 94.0)
    await pm.on_tick("INFY", 93.0)
    trade = dev_state.monitored_trades["INFY"]
    assert trade["status"] == pm.STATUS_EXIT_FAILED
    assert "margin" in trade["exit_error"]
    assert len(kite.orders) == 1  # no automatic retry
    assert dev_state.daily_pnl == 0.0  # nothing was booked
    assert monitor_env[-1]["type"] == "EXIT_FAILED"


async def test_dev_mode_exit_without_kite(use_kite):
    use_kite(None)
    long_trade()
    await pm.on_tick("INFY", 94.0)
    assert "INFY" not in dev_state.monitored_trades
    assert dev_state.daily_pnl == -60.0


# ---- trade log ----------------------------------------------------------------

async def test_trade_log_written_to_configured_path(use_kite):
    use_kite(None)
    short_trade()
    await pm.on_tick("INFY", 89.0)
    text = open(settings.TRADE_LOG_PATH).read()
    assert "TARGET_HIT" in text and "exit=BUY" in text


async def test_unwritable_log_does_not_block_exit(use_kite, monkeypatch):
    kite = use_kite(FakeKite())
    monkeypatch.setattr(settings, "TRADE_LOG_PATH", "/proc/nope/trade.log")
    long_trade()
    await pm.on_tick("INFY", 94.0)
    assert len(kite.orders) == 1
    assert "INFY" not in dev_state.monitored_trades


# ---- registration -------------------------------------------------------------

@pytest.mark.parametrize("kw", [
    dict(side="BUY", sl=101.0),                 # long SL above entry
    dict(side="BUY", target=99.0),              # long target below entry
    dict(side="SELL", sl=95.0, target=90.0),    # short SL below entry
    dict(side="SELL", sl=105.0, target=110.0),  # short target above entry
    dict(side="HOLD"),
    dict(qty=0),
])
def test_bad_brackets_rejected(kw):
    args = dict(trade_id="X", symbol="INFY", qty=10, entry=100.0, sl=95.0, target=110.0, side="BUY")
    args.update(kw)
    with pytest.raises(pm.TradeRegistrationError):
        pm.register_trade(**args)
    assert dev_state.monitored_trades == {}


def test_duplicate_symbol_rejected():
    long_trade()
    with pytest.raises(pm.TradeRegistrationError, match="already monitored"):
        long_trade(trade_id="L2")
    assert dev_state.monitored_trades["INFY"]["trade_id"] == "L1"


def test_side_is_case_insensitive():
    assert short_trade(side="sell")["side"] == "SELL"
