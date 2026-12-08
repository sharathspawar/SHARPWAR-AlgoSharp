from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Optional

import numpy as np
import pandas as pd
import pytest

from app.schemas.strategy import Signal
from app.services.backtest.costs import order_charges
from app.services.backtest.engine import BacktestConfig, BacktestEngine
from app.services.backtest.runner import build_strategy, run_backtest
from app.services.strategy.base import StrategyBase

pytestmark = pytest.mark.asyncio
SYM = "TEST"


def bars(rows, start="2026-12-01 09:15", freq="5min"):
    """rows: list of (open, high, low, close); one session unless index given."""
    idx = pd.date_range(start, periods=len(rows), freq=freq)
    return pd.DataFrame([dict(open=o, high=h, low=l, close=c, volume=1000) for o, h, l, c in rows], index=idx)


def sig(action, qty=10, reason="t"):
    return Signal(strategy_id="t", symbol=SYM, action=action, quantity=qty, reason=reason)


class Scripted(StrategyBase):
    """on_candle returns scripted actions by bar number; optional SL/target in on_tick."""

    def __init__(self, script, sl=None, target=None, qty=10):
        super().__init__("t", {})
        self.script, self.sl, self.target, self.qty = script, sl, target, qty
        self.n = -1
        self.updates = []
        self.ticks = []
        self.long = None

    async def on_tick(self, tick) -> Optional[Signal]:
        self.ticks.append(float(tick.ltp))
        p = float(tick.ltp)
        if self.long is True and self.sl and p <= self.sl:
            self.long = None
            return sig("EXIT_LONG", self.qty, "SL")
        if self.long is True and self.target and p >= self.target:
            self.long = None
            return sig("EXIT_LONG", self.qty, "TARGET")
        return None

    async def on_candle(self, candle) -> Optional[Signal]:
        self.n += 1
        a = self.script.get(self.n)
        if a == "BUY":
            self.long = True
        return sig(a, self.qty) if a else None

    async def on_order_update(self, order):
        self.updates.append(order.status.value)

    def get_state(self):
        return {}

    def reset(self):
        self.n = -1


def cfg(**kw):
    base = dict(initial_capital=100_000, slippage_bps=0.0, product="MIS", bar_seconds=300)
    base.update(kw)
    return BacktestConfig(**base)


# ---------------------------------------------------------------- costs

def test_costs_match_worked_example():
    total = order_charges("BUY", 1e5, "MIS").total + order_charges("SELL", 1e5, "MIS").total
    assert round(total, 2) == 82.68
    cnc = order_charges("BUY", 1e5, "CNC").total + order_charges("SELL", 1e5, "CNC").total
    assert round(cnc, 2) == 237.82


# ---------------------------------------------------------------- fills

async def test_entry_fills_at_next_bar_open_not_signal_bar():
    b = bars([(100, 101, 99, 100), (105, 106, 104, 105), (105, 106, 104, 106), (106, 107, 105, 107)])
    out = await BacktestEngine(Scripted({0: "BUY", 2: "EXIT_LONG"}), cfg()).run(b, SYM)
    t = out.trades[0]
    assert t.entry_price == 105            # bar 1's open, not bar 0's close (100)
    assert t.exit_price == 106             # exit decided at bar 2's close fills at bar 3's OPEN (106), not its close
    assert t.entry_time == b.index[1]


async def test_slippage_is_adverse_on_both_sides():
    b = bars([(100, 100, 100, 100)] * 2 + [(110, 110, 110, 110)] * 2)
    out = await BacktestEngine(Scripted({0: "BUY", 2: "EXIT_LONG"}), cfg(slippage_bps=10)).run(b, SYM)
    t = out.trades[0]
    assert t.entry_price == pytest.approx(100 * 1.001)
    assert t.exit_price == pytest.approx(110 * 0.999)


async def test_short_pnl_and_costs():
    b = bars([(100, 100, 100, 100)] * 2 + [(90, 90, 90, 90)] * 2)
    out = await BacktestEngine(Scripted({0: "SELL", 2: "EXIT_SHORT"}), cfg()).run(b, SYM)
    t = out.trades[0]
    assert t.direction == "SHORT" and t.gross_pnl == pytest.approx(10 * 10)
    expected = order_charges("SELL", 1000, "MIS").total + order_charges("BUY", 900, "MIS").total
    assert t.charges == pytest.approx(expected)
    assert t.net_pnl == pytest.approx(100 - expected)
    assert out.metrics["net_pnl"] == pytest.approx(100 - expected, abs=0.01)


async def test_bar_touching_stop_and_target_counts_as_stop():
    b = bars([(100, 100, 100, 100), (100, 100, 100, 100), (100, 112, 88, 100), (100, 100, 100, 100)])
    s = Scripted({0: "BUY"}, sl=90, target=110)
    out = await BacktestEngine(s, cfg()).run(b, SYM)
    assert out.trades[0].exit_reason == "SL" and out.trades[0].exit_price == 88


async def test_gap_through_stop_fills_at_open():
    b = bars([(100, 100, 100, 100), (100, 100, 100, 100), (80, 85, 79, 84), (84, 84, 84, 84)])
    out = await BacktestEngine(Scripted({0: "BUY"}, sl=90), cfg()).run(b, SYM)
    assert out.trades[0].exit_price == 80        # the open, already through the 90 stop


async def test_mis_auto_square_off_at_session_end():
    day1 = bars([(100, 100, 100, 100), (100, 100, 100, 101), (101, 101, 101, 102)])
    day2 = bars([(200, 200, 200, 200)] * 2, start="2026-12-02 09:15")
    out = await BacktestEngine(Scripted({0: "BUY"}), cfg()).run(pd.concat([day1, day2]), SYM)
    t = out.trades[0]
    assert t.exit_reason == "AUTO_SQUARE_OFF" and t.exit_price == 102   # not the next day's 200


async def test_entry_signal_on_last_bar_is_rejected_not_carried():
    s = Scripted({1: "BUY"})
    day1 = bars([(100, 100, 100, 100)] * 2)
    day2 = bars([(200, 200, 200, 200)] * 2, start="2026-12-02 09:15")
    out = await BacktestEngine(s, cfg()).run(pd.concat([day1, day2]), SYM)
    assert out.trades == [] and "REJECTED" in s.updates


async def test_cnc_cannot_short_and_capital_is_checked():
    s = Scripted({0: "SELL"})
    out = await BacktestEngine(s, cfg(product="CNC")).run(bars([(100,) * 4] * 3), SYM)
    assert out.trades == [] and out.rejected_orders == 1
    s2 = Scripted({0: "BUY"}, qty=2000)                       # ₹2L notional on ₹1L capital
    out2 = await BacktestEngine(s2, cfg()).run(bars([(100,) * 4] * 3), SYM)
    assert out2.trades == [] and s2.updates == ["REJECTED"]


async def test_metrics_are_computed_not_constant():
    rng = np.random.default_rng(1)
    rows, p = [], 100.0
    for _ in range(75 * 5):
        q = p * (1 + rng.normal(0, 0.003))
        rows.append((p, max(p, q) * 1.001, min(p, q) * 0.999, q))
        p = q
    idx = []
    for d in range(5):
        idx += list(pd.date_range(f"2026-12-0{d + 1} 09:15", periods=75, freq="5min"))
    b = pd.DataFrame([dict(open=o, high=h, low=l, close=c, volume=1) for o, h, l, c in rows], index=idx)
    script = {i: ("BUY" if i % 20 == 0 else "EXIT_LONG" if i % 20 == 10 else None) for i in range(len(b))}
    script = {k: v for k, v in script.items() if v}
    out = await BacktestEngine(Scripted(script), cfg(slippage_bps=3)).run(b, SYM)
    m = out.metrics
    assert m["total_trades"] > 5
    assert m["sharpe"] != 2.1 and m["max_drawdown_pct"] <= 0 and 0 <= m["win_rate_pct"] <= 100
    assert m["charges"] > 0 and m["net_pnl"] == pytest.approx(m["gross_pnl"] - m["charges"], abs=0.05)
    assert len(out.equity_curve) == len(b)


# ---------------------------------------------------------------- AlgoSharpCore

def synthetic_market(days=130, sessions=3, seed=7):
    rng = np.random.default_rng(seed)
    dd = pd.bdate_range(end="2026-11-30", periods=days)
    c = 500 * np.exp(np.cumsum(rng.normal(0.001, 0.015, days)))
    daily = pd.DataFrame({"open": c * 0.998, "high": c * 1.01, "low": c * 0.99, "close": c,
                          "volume": rng.integers(1e5, 1e6, days)}, index=dd)
    rows, idx, p = [], [], c[-1]
    for s in range(sessions):
        for t in pd.date_range(f"2026-12-0{s + 1} 09:15", periods=75, freq="5min"):
            q = p * (1 + rng.normal(0.0006, 0.004))
            rows.append(dict(open=p, high=max(p, q) * 1.002, low=min(p, q) * 0.998, close=q, volume=int(rng.integers(1e3, 1e4))))
            idx.append(t)
            p = q
    return daily, pd.DataFrame(rows, index=idx)


async def test_daily_history_has_no_lookahead():
    daily, _ = synthetic_market()
    seen = []
    strat, on_new_day = build_strategy("algosharp_core", SYM, {}, daily, daily)
    orig = strat.set_daily_df
    strat.set_daily_df = lambda df: (seen.append(df.index.max()), orig(df))
    on_new_day(date(2026, 11, 20))
    assert seen[0] < pd.Timestamp("2026-11-20")


async def test_algosharp_core_runs_on_simulated_time():
    daily, intraday = synthetic_market()
    out = await run_backtest("algosharp_core", SYM, intraday, cfg(initial_capital=10_000, leverage=5),
                             {"capital": 10_000}, daily, daily)
    for t in out.trades:
        # entries only inside the strategy's 09:30–13:30 window (+1 bar for the next-open fill),
        # exits no later than the session close: proves it used bar time, not the wall clock.
        assert "09:30" <= t.entry_time.strftime("%H:%M") <= "13:35"
        assert t.exit_time.strftime("%H:%M") <= "15:30"
        assert t.entry_time.date() == t.exit_time.date()
    assert out.metrics["trading_days"] >= 1


async def test_strong_setup_score_over_100_does_not_crash(monkeypatch):
    """A score above 100 used to raise a ValidationError (confidence > 1) inside on_candle."""
    from app.services.strategy import algosharp_core as core
    daily, intraday = synthetic_market()

    def strong(**kw):
        price = kw["df_intraday"]["close"].iloc[-1]
        return dict(symbol=SYM, signal="BUY", entry=price, target=price * 1.02, stop_loss=price * 0.99,
                    reason="forced", confidence=183, live_beta=1.0)
    monkeypatch.setattr(core, "_generate_signal", strong)
    out = await run_backtest("algosharp_core", SYM, intraday, cfg(initial_capital=10_000, leverage=5),
                             {"capital": 10_000}, daily, daily)
    assert out.metrics["total_trades"] > 0


async def test_stagnation_exit_waits_30_minutes():
    """Stagnation used to count ticks and close trades ~1 bar after entry."""
    from app.services.strategy import algosharp_core as core
    daily, intraday = synthetic_market()
    fired = {"n": 0}

    def once(**kw):
        price = kw["df_intraday"]["close"].iloc[-1]
        fired["n"] += 1
        # target far away and stop far away: only the stagnation rule can close it before square-off
        return dict(symbol=SYM, signal="BUY", entry=price, target=price * 1.5, stop_loss=price * 0.5,
                    reason="forced", confidence=80, live_beta=1.0)
    core_gen = core._generate_signal
    core._generate_signal = once
    try:
        out = await run_backtest("algosharp_core", SYM, intraday, cfg(initial_capital=10_000, leverage=5),
                                 {"capital": 10_000}, daily, daily)
    finally:
        core._generate_signal = core_gen
    stagnant = [t for t in out.trades if t.exit_reason == "STAGNANT"]
    assert stagnant, "expected stagnation exits"
    for t in stagnant:
        assert (t.exit_time - t.entry_time).total_seconds() >= 25 * 60   # 30 min from the signal; fill is 1 bar later


def test_unknown_depth_is_neutral_not_infinite_buy_pressure():
    from app.services.analysis.volume import buy_sell_pressure
    assert buy_sell_pressure({}) == 1.0
    assert buy_sell_pressure({"buy_quantity": 0, "sell_quantity": 0}) == 1.0   # Angel LTP mode
    assert buy_sell_pressure({"buy_quantity": 500, "sell_quantity": 0}) == 1.0
    assert buy_sell_pressure({"buy_quantity": 300, "sell_quantity": 100}) == 3.0


# ---------------------------------------------------------------- event filter

def test_event_calendar_rules():
    from app.services.events.calendar import EventCalendar
    from datetime import date
    cal = EventCalendar(
        [{"date": "2026-10-07", "type": "RBI_POLICY", "effect": "same_day"},
         {"date": "2026-09-14", "type": "CPI", "effect": "next_session"},        # Mon → Tue
         {"date": "2026-11-28", "type": "IIP", "effect": "next_session"}],       # Sat → Mon
        {"AXISBANK": ["2026-10-17T12:30:00"],                                    # Saturday results
         "WIPRO": ["2026-10-15T13:30:00"]})                                      # Thursday results
    assert "RBI_POLICY" in cal.block_reason("SBIN", date(2026, 10, 7))
    assert cal.block_reason("SBIN", date(2026, 9, 14)) is None and "CPI" in cal.block_reason("SBIN", date(2026, 9, 15))
    assert "IIP" in cal.block_reason("SBIN", date(2026, 11, 30))
    assert cal.block_reason("AXISBANK", date(2026, 10, 19)) and cal.block_reason("SBIN", date(2026, 10, 19)) is None
    assert cal.block_reason("WIPRO", date(2026, 10, 15)) and cal.block_reason("WIPRO", date(2026, 10, 16))
    assert cal.block_reason("WIPRO", date(2026, 10, 19)) is None


def test_committed_macro_calendar_loads():
    from app.services.events.calendar import EventCalendar
    from datetime import date
    cal = EventCalendar.load()
    assert cal.block_reason("X", date(2026, 12, 4)) and cal.block_reason("X", date(2026, 10, 13))


async def test_backtest_blocks_entries_on_event_days_without_phantom_position():
    from app.services.events.calendar import EventCalendar
    cal = EventCalendar([{"date": "2026-12-01", "type": "RBI_POLICY", "effect": "same_day"}])
    s = Scripted({0: "BUY", 2: "EXIT_LONG"})
    out = await BacktestEngine(s, cfg(), event_calendar=cal).run(bars([(100,) * 4] * 4), SYM)
    assert out.trades == [] and out.metrics["entries_blocked_by_events"] == 1 and "REJECTED" in s.updates


async def test_trade_frequency_controls(monkeypatch):
    from app.services.strategy import algosharp_core as core
    daily, intraday = synthetic_market()
    seen = []

    def scored(**kw):
        seen.append(kw["score_threshold"])
        p = kw["df_intraday"]["close"].iloc[-1]
        return dict(symbol=SYM, signal="BUY", entry=p, target=p * 1.004, stop_loss=p * 0.99,
                    reason="forced", confidence=80, live_beta=1.0)
    monkeypatch.setattr(core, "_generate_signal", scored)
    run = lambda c: run_backtest("algosharp_core", SYM, intraday, cfg(initial_capital=10_000, leverage=5),
                                 {"capital": 10_000, **c}, daily, daily)
    base = await run({})
    one = await run({"max_trades_per_day": 1})
    far = await run({"min_target_pct": 0.0075})            # target only 0.4% away → every setup skipped
    assert base.metrics["total_trades"] > one.metrics["total_trades"]
    by_day = {}
    for t in one.trades:
        by_day[t.entry_time.date()] = by_day.get(t.entry_time.date(), 0) + 1
    assert max(by_day.values()) == 1
    assert far.metrics["total_trades"] == 0
    await run({"score_threshold": 95})
    assert 95 in seen and 60 in seen
