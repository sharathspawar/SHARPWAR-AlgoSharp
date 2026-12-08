"""
Event-driven backtester. Replays bars through the SAME StrategyBase code that runs live.

Execution model (docs/research/ml4t.md Part 4, "realistic fills"):
  * Each bar is replayed as synthetic ticks: open → adverse extreme → favourable extreme →
    close. "Adverse" is relative to the open position (low first for a long, high first for a
    short; low first when flat). So a bar touching both stop and target counts as a stop.
  * A signal returned from on_tick (stop / target / square-off logic) fills AT that tick's
    price plus slippage. A tick at the open that is already beyond a stop fills at the open
    (a gap through the stop).
  * A signal returned from on_candle (made at the bar's close) fills at the NEXT bar's open
    plus slippage. Never at the bar that produced it.
  * MIS positions still open at a session's last bar are closed at its close (broker auto
    square-off). CNC cannot go short.
  * Charges per order: app/services/backtest/costs.py. Slippage: `slippage_bps` per side, adverse.
  * Capital check: the order notional must fit within equity × leverage, otherwise the order
    is REJECTED and the strategy is told so via on_order_update.

Signal semantics (flip-style, works for both existing strategies):
  BUY  → go long  (closing any short first);  SELL → go short (closing any long first);
  EXIT_LONG / EXIT_SHORT → close that side.  HOLD → nothing.

Strategies that need daily history (AlgoSharpCore) get it through `on_new_day`, called before
each session with only the days strictly before it: no look-ahead.
"""
from __future__ import annotations

import math
import uuid
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Callable, Dict, List, Optional

import numpy as np
import pandas as pd
import structlog

from app.models.order import Order, OrderStatus, OrderType, TransactionType
from app.schemas.market import OHLCV, Tick
from app.schemas.strategy import Signal
from app.services.backtest.clock import SimClock
from app.services.backtest.costs import order_charges
from app.services.strategy.base import StrategyBase

logger = structlog.get_logger()

TRADING_DAYS_PER_YEAR = 250


@dataclass
class BacktestConfig:
    initial_capital: float = 100_000.0
    product: str = "MIS"                 # MIS (intraday) or CNC (delivery)
    slippage_bps: float = 3.0            # per side, adverse
    leverage: float = 1.0                # notional allowed = equity × leverage (MIS brokers allow up to 5×)
    bar_seconds: int = 300               # bar length; on_candle runs at bar start + bar_seconds
    ticks_per_bar: str = "ohlc"          # "ohlc" (4 synthetic ticks) or "close" (1 tick)


@dataclass
class Trade:
    symbol: str
    direction: str                       # LONG / SHORT
    qty: int
    entry_time: datetime
    entry_price: float
    exit_time: Optional[datetime] = None
    exit_price: Optional[float] = None
    exit_reason: str = ""
    entry_reason: str = ""
    gross_pnl: float = 0.0
    charges: float = 0.0
    net_pnl: float = 0.0
    bars_held: int = 0


@dataclass
class BacktestOutput:
    trades: List[Trade]
    equity_curve: pd.Series              # equity at each bar close
    metrics: Dict[str, float]
    rejected_orders: int = 0
    warnings: List[str] = field(default_factory=list)


class BacktestEngine:
    def __init__(self, strategy: StrategyBase, config: Optional[BacktestConfig] = None,
                 on_new_day: Optional[Callable[[date], None]] = None, event_calendar=None):
        self.strategy = strategy
        self.cfg = config or BacktestConfig()
        self.on_new_day = on_new_day
        self.events = event_calendar          # optional EventCalendar: blocks new entries on event days
        self.blocked_by_events = 0
        self.clock = SimClock()
        if hasattr(strategy, "clock"):
            strategy.clock = self.clock    # strategy reads historical time, not the wall clock

    # ------------------------------------------------------------------ run

    async def run(self, bars: pd.DataFrame, symbol: str) -> BacktestOutput:
        """
        bars: DataFrame indexed by bar START time (naive IST), columns open, high, low, close,
        volume, sorted ascending, one symbol.
        """
        if bars.empty:
            raise ValueError("no bars to backtest")
        bars = bars.sort_index()
        cfg = self.cfg
        self.symbol = symbol
        self.cash = float(cfg.initial_capital)
        self.pos_qty = 0                 # signed: >0 long, <0 short
        self.open_trade: Optional[Trade] = None
        self.trades: List[Trade] = []
        self.rejected = 0
        pending: Optional[Signal] = None
        equity_points = []
        in_position_bars = 0
        traded_notional = 0.0
        self._traded_notional = 0.0

        self.strategy.reset()
        self.strategy.start()

        days = bars.index.normalize()
        last_bar_of_day = pd.Series(days).shift(-1).ne(pd.Series(days)).to_numpy()
        prev_close_by_day = bars["close"].groupby(days).last().shift(1)
        day_open = day_high = day_low = None
        current_day = None

        for i, (ts, bar) in enumerate(bars.iterrows()):
            d = ts.normalize()
            if d != current_day:
                current_day = d
                day_open, day_high, day_low = float(bar["open"]), float(bar["high"]), float(bar["low"])
                if self.on_new_day:
                    self.on_new_day(d.date())
            day_high = max(day_high, float(bar["high"]))
            day_low = min(day_low, float(bar["low"]))
            prev_close = prev_close_by_day.get(d)
            prev_close = float(prev_close) if prev_close is not None and not pd.isna(prev_close) else day_open

            # 1. Orders decided at the previous bar's close fill at this bar's open.
            self.clock.set(ts)
            if pending is not None:
                await self._execute(pending, float(bar["open"]), ts, fill_reason_suffix="next_open")
                pending = None

            # 2. Intra-bar ticks (exits, square-off logic in on_tick).
            for price, tick_time in self._tick_path(ts, bar):
                self.clock.set(tick_time)
                tick = Tick(symbol=symbol, exchange="NSE", timestamp=tick_time,
                            ltp=Decimal(str(round(price, 4))), open=Decimal(str(day_open)),
                            high=Decimal(str(day_high)), low=Decimal(str(day_low)),
                            close=Decimal(str(prev_close)),   # live Angel ticks carry the previous close here
                            volume=int(bar["volume"]))
                sig = await self.strategy.on_tick(tick)
                if sig is not None and sig.action != "HOLD":
                    await self._execute(sig, price, tick_time)

            # 3. Bar closes: strategy sees the candle; any entry fills at the next bar's open.
            close_time = ts + timedelta(seconds=cfg.bar_seconds)
            self.clock.set(close_time)
            candle = OHLCV(symbol=symbol, timestamp=ts, open=Decimal(str(bar["open"])),
                           high=Decimal(str(bar["high"])), low=Decimal(str(bar["low"])),
                           close=Decimal(str(bar["close"])), volume=int(bar["volume"]))
            sig = await self.strategy.on_candle(candle)
            if sig is not None and sig.action != "HOLD":
                pending = sig

            # 4. MIS auto square-off at the session's last bar.
            if last_bar_of_day[i]:
                if cfg.product == "MIS" and self.pos_qty != 0:
                    await self._close(float(bar["close"]), close_time, "AUTO_SQUARE_OFF")
                if cfg.product == "MIS" and pending is not None:
                    # An intraday order cannot carry to the next session: tell the strategy it was rejected.
                    await self._notify(pending, OrderStatus.REJECTED, float(bar["close"]), "session closed")
                    self.rejected += 1
                    pending = None

            # 5. Mark to market.
            if self.pos_qty != 0:
                in_position_bars += 1
                if self.open_trade:
                    self.open_trade.bars_held += 1
            equity_points.append((close_time, self.cash + self.pos_qty * float(bar["close"])))

        # Close anything still open at the last price (end of data).
        if self.pos_qty != 0:
            last_ts = bars.index[-1] + timedelta(seconds=cfg.bar_seconds)
            await self._close(float(bars["close"].iloc[-1]), last_ts, "END_OF_DATA")
            equity_points[-1] = (equity_points[-1][0], self.cash)

        equity = pd.Series(dict(equity_points)).sort_index()
        metrics = compute_metrics(self.trades, equity, cfg.initial_capital, in_position_bars,
                                  len(bars), self._traded_notional)
        metrics["entries_blocked_by_events"] = self.blocked_by_events
        return BacktestOutput(self.trades, equity, metrics, self.rejected)

    # ------------------------------------------------------------------ execution

    def _tick_path(self, ts: datetime, bar) -> List[tuple]:
        o, h, l, c = (float(bar[k]) for k in ("open", "high", "low", "close"))
        step = timedelta(seconds=max(1, self.cfg.bar_seconds // 4))
        if self.cfg.ticks_per_bar == "close":
            return [(c, ts + timedelta(seconds=self.cfg.bar_seconds - 1))]
        adverse_first_high = self.pos_qty < 0          # short: high is adverse
        mid = [h, l] if adverse_first_high else [l, h]
        return [(o, ts), (mid[0], ts + step), (mid[1], ts + 2 * step), (c, ts + 3 * step)]

    def _slip(self, price: float, side: str) -> float:
        s = self.cfg.slippage_bps / 1e4
        return price * (1 + s) if side == "BUY" else price * (1 - s)

    async def _execute(self, sig: Signal, ref_price: float, t: datetime, fill_reason_suffix: str = "") -> None:
        action = sig.action
        if action == "EXIT_LONG":
            if self.pos_qty > 0:
                await self._close(ref_price, t, sig.reason or "EXIT_LONG")
            return
        if action == "EXIT_SHORT":
            if self.pos_qty < 0:
                await self._close(ref_price, t, sig.reason or "EXIT_SHORT")
            return
        want_long = action == "BUY"
        if (want_long and self.pos_qty > 0) or (not want_long and self.pos_qty < 0):
            return                                    # already positioned that way
        if self.pos_qty != 0:                          # flip: close the opposite side first
            await self._close(ref_price, t, f"FLIP_TO_{action}")
        if self.events is not None:
            why = self.events.block_reason(self.symbol, t.date())
            if why:
                await self._notify(sig, OrderStatus.REJECTED, ref_price, why)
                self.blocked_by_events += 1
                return
        if not want_long and self.cfg.product == "CNC":
            await self._notify(sig, OrderStatus.REJECTED, ref_price, "short not allowed in CNC")
            self.rejected += 1
            return
        qty = int(sig.quantity)
        side = "BUY" if want_long else "SELL"
        fill = self._slip(ref_price, side)
        notional = fill * qty
        equity_now = self.cash  # flat here, so equity == cash
        if qty <= 0 or notional > equity_now * self.cfg.leverage:
            await self._notify(sig, OrderStatus.REJECTED, ref_price, "insufficient capital")
            self.rejected += 1
            return
        ch = order_charges(side, notional, self.cfg.product).total
        self.cash -= ch
        self.cash -= notional if want_long else -notional
        self.pos_qty = qty if want_long else -qty
        self._traded_notional += notional
        self.open_trade = Trade(symbol=self.symbol, direction="LONG" if want_long else "SHORT", qty=qty,
                                entry_time=t, entry_price=fill, charges=ch,
                                entry_reason=(sig.reason or "")[:200])
        await self._notify(sig, OrderStatus.FILLED, fill)

    async def _close(self, ref_price: float, t: datetime, reason: str) -> None:
        if self.pos_qty == 0 or self.open_trade is None:
            return
        long = self.pos_qty > 0
        side = "SELL" if long else "BUY"
        qty = abs(self.pos_qty)
        fill = self._slip(ref_price, side)
        notional = fill * qty
        ch = order_charges(side, notional, self.cfg.product).total
        self.cash -= ch
        self.cash += notional if long else -notional
        self._traded_notional += notional
        tr = self.open_trade
        tr.exit_time, tr.exit_price, tr.exit_reason = t, fill, reason
        tr.gross_pnl = (fill - tr.entry_price) * qty * (1 if long else -1)
        tr.charges += ch
        tr.net_pnl = tr.gross_pnl - tr.charges
        self.trades.append(tr)
        self.open_trade = None
        self.pos_qty = 0

    async def _notify(self, sig: Signal, status: OrderStatus, price: float, note: str = "") -> None:
        order = Order(
            id=uuid.uuid4(), client_order_id=f"BT-{uuid.uuid4().hex[:8]}", symbol=sig.symbol,
            exchange="NSE", order_type=OrderType.MARKET,
            transaction_type=TransactionType.BUY if sig.action == "BUY" else TransactionType.SELL,
            quantity=Decimal(str(sig.quantity)), price=sig.price if sig.price is not None else Decimal(str(round(price, 4))),
            average_price=Decimal(str(round(price, 4))), status=status, user_id=uuid.uuid4(),
        )
        try:
            await self.strategy.on_order_update(order)
        except Exception as e:  # a strategy bug must not abort the backtest silently
            logger.warning("on_order_update raised", error=str(e))


# ---------------------------------------------------------------------- metrics

def compute_metrics(trades: List[Trade], equity: pd.Series, initial: float,
                    bars_in_position: int, total_bars: int, traded_notional: float) -> Dict[str, float]:
    net = [t.net_pnl for t in trades]
    gross = [t.gross_pnl for t in trades]
    wins = [x for x in net if x > 0]
    losses = [x for x in net if x <= 0]
    daily = equity.groupby(equity.index.normalize()).last()
    daily = pd.concat([pd.Series([initial], index=[daily.index[0] - pd.Timedelta(days=1)]), daily]) if len(daily) else daily
    rets = daily.pct_change().dropna()
    sr_d = float(rets.mean() / rets.std()) if len(rets) > 1 and rets.std() > 0 else float("nan")
    n = len(rets)
    sharpe = sr_d * math.sqrt(TRADING_DAYS_PER_YEAR) if not math.isnan(sr_d) else float("nan")
    # Lo (2002) standard error of the Sharpe ratio, annualised.
    sharpe_se = math.sqrt((1 + 0.5 * sr_d ** 2) / n) * math.sqrt(TRADING_DAYS_PER_YEAR) if n > 1 and not math.isnan(sr_d) else float("nan")
    dd = float((equity / equity.cummax() - 1).min()) if len(equity) else 0.0
    final = float(equity.iloc[-1]) if len(equity) else initial
    total_charges = sum(t.charges for t in trades)
    avg_notional = (sum(t.entry_price * t.qty for t in trades) / len(trades)) if trades else 0.0
    years = max(n, 1) / TRADING_DAYS_PER_YEAR
    m = {
        "total_trades": len(trades),
        "long_trades": sum(1 for t in trades if t.direction == "LONG"),
        "short_trades": sum(1 for t in trades if t.direction == "SHORT"),
        "win_rate_pct": round(100 * len(wins) / len(trades), 2) if trades else 0.0,
        "profit_factor": round(sum(wins) / abs(sum(losses)), 3) if losses and sum(losses) != 0 else (float("inf") if wins else 0.0),
        "avg_win": round(float(np.mean(wins)), 2) if wins else 0.0,
        "avg_loss": round(float(np.mean(losses)), 2) if losses else 0.0,
        "expectancy_per_trade": round(float(np.mean(net)), 2) if net else 0.0,
        "gross_pnl": round(sum(gross), 2),
        "charges": round(total_charges, 2),
        "net_pnl": round(final - initial, 2),
        "return_pct": round(100 * (final / initial - 1), 3),
        "cagr_pct": round(100 * ((final / initial) ** (1 / years) - 1), 3) if final > 0 and n > 20 else float("nan"),
        "sharpe": round(sharpe, 3) if not math.isnan(sharpe) else float("nan"),
        "sharpe_std_error": round(sharpe_se, 3) if not math.isnan(sharpe_se) else float("nan"),
        "max_drawdown_pct": round(100 * dd, 3),
        "exposure_pct": round(100 * bars_in_position / total_bars, 2) if total_bars else 0.0,
        "turnover_x": round(traded_notional / initial, 2) if initial else 0.0,
        "trading_days": n,
        # Cost per round trip the strategy could absorb before its gross edge is gone.
        "breakeven_cost_bp_per_round_trip": round(1e4 * (sum(gross) / len(trades)) / avg_notional, 2) if trades and avg_notional else 0.0,
        "avg_cost_bp_per_round_trip": round(1e4 * (total_charges / len(trades)) / avg_notional, 2) if trades and avg_notional else 0.0,
    }
    exits: Dict[str, int] = {}
    for t in trades:
        exits[t.exit_reason.split(" ")[0]] = exits.get(t.exit_reason.split(" ")[0], 0) + 1
    m["exit_reasons"] = exits
    return m


def trades_as_dicts(trades: List[Trade]) -> List[dict]:
    out = []
    for t in trades:
        d = asdict(t)
        for k in ("entry_time", "exit_time"):
            d[k] = d[k].isoformat() if d[k] else None
        for k in ("entry_price", "exit_price", "gross_pnl", "charges", "net_pnl"):
            d[k] = round(d[k], 4) if d[k] is not None else None
        out.append(d)
    return out
