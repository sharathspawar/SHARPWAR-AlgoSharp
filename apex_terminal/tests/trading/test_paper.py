import json
from datetime import datetime, timedelta
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from app.core.dev_state import dev_state
from app.schemas.market import Tick
from app.schemas.strategy import Signal
from app.services.backtest.clock import SimClock
from app.services.backtest.costs import order_charges
from app.services.strategy import algosharp_core as core
from app.services.trading.paper_broker import PaperBroker
from app.services.trading.session import TradingSession
from app.services.data_ingestion.angel_feed import AngelSymbolNotFound

pytestmark = pytest.mark.asyncio
DAY = datetime(2026, 12, 9)


def sig(action, sym="SBIN", qty=10, sl=None, target=None):
    return Signal(strategy_id="t", symbol=sym, action=action, quantity=qty, reason="t",
                  sl_price=Decimal(str(sl)) if sl else None, target_price=Decimal(str(target)) if target else None)


# ---------------------------------------------------------------- broker

def test_broker_fill_costs_and_resting_stop(tmp_path):
    b = PaperBroker(capital=10_000, slippage_bps=10, log_path=str(tmp_path / "t.jsonl"))
    r = b.execute(sig("BUY", sl=95), 100.0, DAY)
    assert r.status == "FILLED" and r.fill_price == pytest.approx(100.1)
    assert b.on_price("SBIN", 96.0, DAY) is None               # above the stop
    t = b.on_price("SBIN", 94.0, DAY)                            # through the resting stop
    assert t.exit_reason == "BROKER_STOP" and t.exit_price == pytest.approx(94 * 0.999)
    expected = order_charges("BUY", 1001.0, "MIS").total + order_charges("SELL", 939.06, "MIS").total
    assert t.charges == pytest.approx(expected, abs=0.01)
    assert b.realized_pnl == pytest.approx(t.net_pnl)
    assert json.loads((tmp_path / "t.jsonl").read_text(encoding="utf-8"))["mode"] == "paper"


def test_broker_rejects():
    b = PaperBroker(capital=10_000, leverage=1)
    assert b.execute(sig("BUY", qty=200), 100.0, DAY).status == "REJECTED"        # ₹20k > ₹10k
    assert PaperBroker(product="CNC").execute(sig("SELL"), 100.0, DAY).status == "REJECTED"
    b.execute(sig("BUY"), 100.0, DAY)
    assert b.execute(sig("SELL"), 100.0, DAY).status == "REJECTED"                # already long
    assert b.execute(sig("EXIT_SHORT"), 100.0, DAY).status == "IGNORED"


def test_short_round_trip():
    b = PaperBroker(slippage_bps=0)
    b.execute(sig("SELL", sl=105), 100.0, DAY)
    t = b.execute(sig("EXIT_SHORT"), 90.0, DAY).closed
    assert t.direction == "SHORT" and t.gross_pnl == 100.0


# ---------------------------------------------------------------- session

def make_fetch(symbols, intraday_bars, unknown=()):
    rng = np.random.default_rng(3)
    days = pd.bdate_range(end=DAY - timedelta(days=1), periods=130)
    calls = []

    async def fetch(symbol, interval, start, end):
        calls.append((symbol, interval))
        if symbol in unknown:
            raise AngelSymbolNotFound(symbol)
        if interval == "1d":
            c = 500 * np.exp(np.cumsum(rng.normal(0, 0.01, len(days))))
            return [[d.isoformat() + "+05:30", x, x * 1.01, x * 0.99, x, 100000] for d, x in zip(days, c)]
        rows = intraday_bars.get(symbol, [])
        return [r for r in rows if datetime.fromisoformat(r[0][:19]) <= end]
    fetch.calls = calls
    return fetch


def bars_for(n, start_price=500.0):
    out, p = [], start_price
    for i in range(n):
        t = datetime(2026, 12, 9, 9, 15) + timedelta(minutes=5 * i)
        out.append([t.isoformat() + "+05:30", p, p * 1.002, p * 0.998, p * 1.001, 5000])
        p *= 1.001
    return out


async def session_at(clock_time, symbols=("SBIN",), bars=None, unknown=(), **kw):
    clock = SimClock(clock_time)
    fetch = make_fetch(symbols, bars or {}, unknown)
    s = TradingSession(list(symbols) + list(unknown), fetch, clock=clock, request_spacing_s=0, **kw)
    for sym in list(symbols) + list(unknown):
        s.strategies[sym] = core.AlgoSharpCore(f"p-{sym}", {"symbol": sym, "clock": clock})
    await s.seed_day()
    s.running = True
    return s, clock


@pytest.fixture(autouse=True)
def clean():
    dev_state.trading_halted = False
    yield
    dev_state.trading_halted = False


async def test_feeds_only_closed_candles_once():
    s, clock = await session_at(datetime(2026, 12, 9, 9, 31), bars={"SBIN": bars_for(10)})
    assert await s.poll_candles() == 3            # 09:15, 09:20, 09:25 closed; 09:30 still open at 09:31
    assert await s.poll_candles() == 0            # no duplicates
    clock.set(datetime(2026, 12, 9, 9, 36))
    assert await s.poll_candles() == 1            # 09:30 bar now closed


async def test_unknown_symbol_dropped():
    s, _ = await session_at(datetime(2026, 12, 9, 9, 0), unknown=("ZOMATO",))
    assert s.dropped == ["ZOMATO"] and "ZOMATO" not in s.symbols and "ZOMATO" not in s.strategies


def force_buy(monkeypatch):
    def strong(**kw):
        p = kw["df_intraday"]["close"].iloc[-1]
        return dict(symbol=kw["symbol"], signal="BUY", entry=p, target=p * 1.05, stop_loss=p * 0.98,
                    reason="forced", confidence=80, live_beta=1.0)
    monkeypatch.setattr(core, "_generate_signal", strong)


async def test_entry_and_rejection_reach_strategy(monkeypatch):
    force_buy(monkeypatch)
    s, clock = await session_at(datetime(2026, 12, 9, 11, 0), bars={"SBIN": bars_for(30)})
    dev_state.trading_halted = True
    await s.poll_candles()
    assert s.broker.positions == {} and s.blocked and "halted" in s.blocked[-1]["reason"]
    assert s.strategies["SBIN"]._position is None          # told REJECTED: no phantom position
    dev_state.trading_halted = False
    clock.set(datetime(2026, 12, 9, 11, 36))
    s.strategies["SBIN"]._last_signal_time = None
    s.last_candle["SBIN"] = datetime(2026, 12, 9, 11, 25)
    await s.handle_signal(sig("BUY", sl=490), 500.0)
    assert "SBIN" in s.broker.positions and s.entries_today == 1


async def test_entry_limits(monkeypatch):
    s, _ = await session_at(datetime(2026, 12, 9, 11, 0), symbols=("A", "B", "C"), max_trades_per_day=2)
    await s.handle_signal(sig("BUY", sym="A"), 100.0)
    await s.handle_signal(sig("BUY", sym="B"), 100.0)
    await s.handle_signal(sig("BUY", sym="C"), 100.0)
    assert set(s.broker.positions) == {"A", "B"} and "trades per day" in s.blocked[-1]["reason"]
    # exits are never blocked
    await s.handle_signal(sig("EXIT_LONG", sym="A"), 100.0)
    assert "A" not in s.broker.positions


async def test_daily_loss_limit_blocks_entries():
    s, _ = await session_at(datetime(2026, 12, 9, 11, 0), symbols=("A", "B"), max_daily_loss=500)
    await s.handle_signal(sig("BUY", sym="A", qty=100), 100.0)
    s.last_price["A"] = 94.0                                 # −₹600 unrealised
    await s.handle_signal(sig("BUY", sym="B"), 100.0)
    assert "B" not in s.broker.positions and "daily loss" in s.blocked[-1]["reason"]


async def test_broker_stop_on_tick_flattens_strategy():
    s, clock = await session_at(datetime(2026, 12, 9, 11, 0))
    await s.handle_signal(sig("BUY", sl=490), 500.0)
    s.strategies["SBIN"]._position = {"direction": "BUY", "entry": 500.0, "target": 999.0, "stop_loss": 1.0,
                                      "qty": 10, "opened_at": clock.now()}   # strategy stop far away
    s.strategies["SBIN"].start()
    tick = Tick(symbol="SBIN", exchange="NSE", timestamp=clock.now(), ltp=Decimal("489"), open=Decimal("500"),
                high=Decimal("500"), low=Decimal("489"), close=Decimal("500"), volume=0)
    await s.on_tick(tick)
    assert s.broker.positions == {} and s.broker.trades[-1].exit_reason == "BROKER_STOP"
    assert s.strategies["SBIN"]._position is None


async def test_kill_switch_flatten():
    s, _ = await session_at(datetime(2026, 12, 9, 11, 0), symbols=("A", "B"))
    await s.handle_signal(sig("BUY", sym="A"), 100.0)
    await s.handle_signal(sig("SELL", sym="B"), 100.0)
    closed = await s.flatten("KILL_SWITCH")
    assert {t.symbol for t in closed} == {"A", "B"} and s.broker.positions == {}


async def test_other_errors_do_not_drop_a_symbol():
    clock = SimClock(datetime(2026, 12, 9, 9, 0))

    async def broken(symbol, interval, start, end):
        raise KeyError("ONE_DAY")          # e.g. a bug elsewhere, not "symbol not found"
    s = TradingSession(["SBIN"], broken, clock=clock, request_spacing_s=0)
    s.strategies["SBIN"] = core.AlgoSharpCore("p", {"symbol": "SBIN", "clock": clock})
    await s.seed_day()
    assert s.dropped == [] and "SBIN" in s.strategies and s.errors


async def test_paper_session_blocks_entries_on_event_days_only():
    from app.services.events.calendar import EventCalendar
    cal = EventCalendar([], {"A": ["2026-12-09T15:30:00"]})
    s, _ = await session_at(datetime(2026, 12, 9, 11, 0), symbols=("A", "B"), event_calendar=cal)
    await s.handle_signal(sig("BUY", sym="A"), 100.0)
    await s.handle_signal(sig("BUY", sym="B"), 100.0)
    assert set(s.broker.positions) == {"B"} and "A results" in s.blocked[-1]["reason"]
