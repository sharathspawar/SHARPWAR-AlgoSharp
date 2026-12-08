"""
Glue for running a backtest: build a strategy by name, load candles, seed daily history
day by day (only days strictly before the session: no look-ahead), run the engine.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Callable, Optional, Tuple

import pandas as pd

from app.services.backtest.engine import BacktestConfig, BacktestEngine, BacktestOutput
from app.services.data_ingestion.angel_feed import CANDLE_INTERVALS, angel_feed
from app.services.strategy.algosharp_core import AlgoSharpCore
from app.services.strategy.base import StrategyBase
from app.services.strategy.vwap_crossover import VWAPCrossover

STRATEGIES = ("algosharp_core", "vwap_crossover")
INTERVAL_SECONDS = {"1m": 60, "3m": 180, "5m": 300, "10m": 600, "15m": 900, "30m": 1800, "1h": 3600}


def build_strategy(name: str, symbol: str, config: dict,
                   daily: Optional[pd.DataFrame] = None,
                   nifty: Optional[pd.DataFrame] = None) -> Tuple[StrategyBase, Optional[Callable[[date], None]]]:
    cfg = {**config, "symbol": symbol}
    if name == "vwap_crossover":
        return VWAPCrossover("backtest", cfg), None
    if name == "algosharp_core":
        if daily is None or daily.empty:
            raise ValueError("algosharp_core needs daily candles (it scores supply/demand zones on 90 days)")
        strat = AlgoSharpCore("backtest", cfg)

        def on_new_day(d: date) -> None:
            cutoff = pd.Timestamp(d)
            strat.set_daily_df(daily[daily.index < cutoff])
            if nifty is not None and not nifty.empty:
                strat.set_nifty_df(nifty[nifty.index < cutoff].tail(90))
        return strat, on_new_day
    raise ValueError(f"unknown strategy {name!r}; choose from {', '.join(STRATEGIES)}")


def rows_to_frame(rows: list) -> pd.DataFrame:
    """Angel candle rows [[iso_time, o, h, l, c, v], ...] → DataFrame indexed by naive IST bar start."""
    if not rows:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
    df = pd.DataFrame(rows, columns=["time", "open", "high", "low", "close", "volume"])
    t = pd.to_datetime(df.pop("time"))
    if t.dt.tz is not None:
        t = t.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    df.index = t
    return df[~df.index.duplicated()].sort_index().astype(float)


async def angel_candles(symbol: str, interval: str, start: datetime, end: datetime) -> pd.DataFrame:
    """Fetch [start, end] from Angel in chunks within its per-request day limit."""
    _, max_days = CANDLE_INTERVALS[interval]
    frames, t = [], start
    while t < end:
        t2 = min(end, t + timedelta(days=max_days - 1))
        frames.append(rows_to_frame(await angel_feed.get_candles(symbol, interval, t, t2)))
        t = t2 + timedelta(minutes=1)
    frames = [f for f in frames if not f.empty]
    if not frames:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
    out = pd.concat(frames)
    return out[~out.index.duplicated()].sort_index()


async def run_backtest(strategy: str, symbol: str, bars: pd.DataFrame, config: BacktestConfig,
                       strategy_config: Optional[dict] = None, daily: Optional[pd.DataFrame] = None,
                       nifty: Optional[pd.DataFrame] = None, event_calendar=None) -> BacktestOutput:
    strat, on_new_day = build_strategy(strategy, symbol, strategy_config or {}, daily, nifty)
    engine = BacktestEngine(strat, config, on_new_day=on_new_day, event_calendar=event_calendar)
    return await engine.run(bars, symbol)
