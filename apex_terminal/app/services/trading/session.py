"""
Live trading session: AlgoSharpCore on live Angel One data, orders to a broker.
Today the broker is PaperBroker (no real orders). A Kite broker with broker-side SL-M stops
plugs into the same place later (docs/KITE_ORDERS.md).

Data flow:
  * Each morning: 150 days of daily candles per symbol + NIFTY 50 seed the strategy (only
    days before today).
  * Every 5 minutes during market hours: the just-closed 5-minute candle per symbol is fetched
    from Angel (Angel's LTP ticks carry no volume, and the strategy scores volume).
  * Every live tick: the strategy's exit checks, then the broker's resting stops (backup).

Every order passes the entry gate (kill-switch halt, daily loss limit, trades per day, open
positions). Exits are never blocked. Every result (filled or rejected) is reported back to
the strategy, so it never believes it holds a position it doesn't.
"""
from __future__ import annotations

import asyncio
import uuid
from collections import deque
from datetime import datetime, time as dtime, timedelta
from decimal import Decimal
from typing import Awaitable, Callable, Deque, Dict, List, Optional

import pandas as pd
import structlog

from app.core.dev_state import dev_state
from app.core.trading_config import MAX_DAILY_LOSS, MAX_TRADES_PER_DAY
from app.models.order import Order, OrderStatus, OrderType, TransactionType
from app.schemas.market import OHLCV, Tick
from app.schemas.strategy import Signal
from app.services.backtest.clock import WallClock
from app.services.backtest.runner import rows_to_frame
from app.services.data_ingestion.angel_feed import AngelSymbolNotFound
from app.services.strategy.algosharp_core import AlgoSharpCore
from app.services.trading.paper_broker import PaperBroker, PaperTrade

logger = structlog.get_logger()

FetchFn = Callable[[str, str, datetime, datetime], Awaitable[list]]
EventFn = Callable[[dict], Awaitable[None]]

MARKET_OPEN, MARKET_CLOSE = dtime(9, 15), dtime(15, 30)
FORCE_SQUARE_OFF = dtime(15, 15)       # backup if the strategy's own 15:10 exit didn't fire
BAR = timedelta(minutes=5)
CANDLE_REQUEST_SPACING_S = 1.6         # Angel getCandleData: 40/min → stay under it
MAX_OPEN_POSITIONS = 5


class TradingSession:
    def __init__(self, symbols: List[str], fetch: FetchFn, *, capital: float = 10_000.0,
                 broker: Optional[PaperBroker] = None, clock=None, on_event: Optional[EventFn] = None,
                 max_trades_per_day: int = MAX_TRADES_PER_DAY, max_daily_loss: float = MAX_DAILY_LOSS,
                 max_open_positions: int = MAX_OPEN_POSITIONS, request_spacing_s: float = CANDLE_REQUEST_SPACING_S,
                 event_calendar=None):
        self.symbols = [s.upper() for s in symbols]
        self.fetch = fetch
        self.clock = clock or WallClock()
        self.broker = broker or PaperBroker(capital=capital)
        self.on_event = on_event
        self.max_trades_per_day = max_trades_per_day
        self.max_daily_loss = max_daily_loss
        self.max_open_positions = max_open_positions
        self.request_spacing_s = request_spacing_s
        self.events = event_calendar          # optional EventCalendar: no new entries on scheduled event days
        self.strategies: Dict[str, AlgoSharpCore] = {}
        self.last_price: Dict[str, float] = {}
        self.last_candle: Dict[str, datetime] = {}
        self.day: Optional[datetime] = None
        self.entries_today = 0
        self.blocked: Deque[dict] = deque(maxlen=50)
        self.errors: Deque[str] = deque(maxlen=20)
        self.dropped: List[str] = []
        self.running = False
        self.started_at: Optional[datetime] = None
        self.last_poll: Optional[datetime] = None
        self._task: Optional[asyncio.Task] = None

    # ------------------------------------------------------------------ lifecycle

    async def start(self) -> None:
        if self.running:
            return
        for s in self.symbols:
            self.strategies[s] = AlgoSharpCore(f"paper-{s}", {"symbol": s, "capital": self.broker.capital,
                                                              "clock": self.clock})
        await self.seed_day()
        self.running = True
        self.started_at = self.clock.now()
        self._task = asyncio.create_task(self._loop())
        logger.info("Paper trading started", symbols=len(self.symbols))

    async def stop(self, reason: str = "stopped") -> List[PaperTrade]:
        self.running = False
        if self._task:
            self._task.cancel()
            self._task = None
        closed = self.broker.square_off_all(self.last_price, self.clock.now(), reason.upper())
        for t in closed:
            self._strategy_flat(t.symbol)
            await self._emit({"type": "PAPER_EXIT", "trade": t.__dict__})
        return closed

    async def flatten(self, reason: str) -> List[PaperTrade]:
        """Close every paper position now (kill switch). The session keeps running; the halt blocks entries."""
        closed = self.broker.square_off_all(self.last_price, self.clock.now(), reason.upper())
        for t in closed:
            self._strategy_flat(t.symbol)
            await self._emit({"type": "PAPER_EXIT", "trade": t.__dict__})
        return closed

    async def seed_day(self) -> None:
        now = self.clock.now()
        today = now.replace(hour=0, minute=0, second=0, microsecond=0)
        start = today - timedelta(days=150)
        nifty = await self._daily("NIFTY 50", start, now, today)
        for s, strat in list(self.strategies.items()):
            strat.reset()
            strat.start()
            daily = await self._daily(s, start, now, today)
            if s not in self.strategies:
                continue
            if daily.empty:
                self.errors.append(f"{now:%H:%M} {s}: no daily history")
            strat.set_daily_df(daily)
            if not nifty.empty:
                strat.set_nifty_df(nifty.tail(90))
        self.day = today
        self.entries_today = 0
        self.last_candle = {}
        self.broker.new_day()

    async def _daily(self, symbol: str, start: datetime, now: datetime, today: datetime) -> pd.DataFrame:
        try:
            df = rows_to_frame(await self.fetch(symbol, "1d", start, now))
            await asyncio.sleep(self.request_spacing_s)
            return df[df.index < today]
        except AngelSymbolNotFound:
            # Not in Angel's instrument list (renamed or delisted ticker): stop trading it.
            if symbol in self.strategies:
                self.strategies.pop(symbol)
                self.symbols = [x for x in self.symbols if x != symbol]
                self.dropped.append(symbol)
                self.errors.append(f"{now:%H:%M} {symbol}: not found at Angel, dropped (renamed or delisted?)")
            return pd.DataFrame()
        except Exception as e:
            self.errors.append(f"{now:%H:%M} {symbol} daily: {e}")
            return pd.DataFrame()

    async def _loop(self) -> None:
        while self.running:
            try:
                now = self.clock.now()
                if self.day is None or now.date() != self.day.date():
                    await self.seed_day()
                if now.weekday() < 5 and MARKET_OPEN <= now.time() < MARKET_CLOSE:
                    await self.poll_candles()
                    if now.time() >= FORCE_SQUARE_OFF and self.broker.positions:
                        for t in self.broker.square_off_all(self.last_price, now, "SESSION_SQUARE_OFF"):
                            self._strategy_flat(t.symbol)
                            await self._emit({"type": "PAPER_EXIT", "trade": t.__dict__})
            except asyncio.CancelledError:
                raise
            except Exception as e:  # keep the session alive; surface the error
                self.errors.append(f"{self.clock.now():%H:%M} loop: {e}")
                logger.error("Paper session loop error", error=str(e))
            await asyncio.sleep(self._seconds_to_next_bar())

    def _seconds_to_next_bar(self) -> float:
        now = self.clock.now()
        nxt = (now.replace(second=0, microsecond=0) - timedelta(minutes=now.minute % 5)) + BAR
        return max(1.0, (nxt - now).total_seconds() + 5)   # 5 s after the bar closes

    # ------------------------------------------------------------------ data in

    async def poll_candles(self) -> int:
        """Fetch today's 5-minute candles and feed any newly closed ones. Returns candles fed."""
        now = self.clock.now()
        self.last_poll = now
        session_open = datetime.combine(now.date(), MARKET_OPEN)
        fed = 0
        for s in self.symbols:
            try:
                df = rows_to_frame(await self.fetch(s, "5m", session_open, now))
            except Exception as e:
                self.errors.append(f"{now:%H:%M} {s} 5m: {e}")
                continue
            df = df[(df.index.date == now.date()) & (df.index + BAR <= now)]   # closed bars only
            last = self.last_candle.get(s)
            if last is not None:
                df = df[df.index > last]
            for ts, row in df.iterrows():
                await self.on_candle(s, ts, row)
                fed += 1
            if self.request_spacing_s:
                await asyncio.sleep(self.request_spacing_s)
        return fed

    async def on_candle(self, symbol: str, ts: datetime, row) -> None:
        self.last_candle[symbol] = ts
        self.last_price.setdefault(symbol, float(row["close"]))
        strat = self.strategies.get(symbol)
        if strat is None:
            return
        candle = OHLCV(symbol=symbol, timestamp=ts, open=Decimal(str(row["open"])), high=Decimal(str(row["high"])),
                       low=Decimal(str(row["low"])), close=Decimal(str(row["close"])), volume=int(row["volume"]))
        sig = await strat.on_candle(candle)
        if sig is not None:
            await self.handle_signal(sig, self.last_price.get(symbol, float(row["close"])))

    async def on_tick(self, tick: Tick) -> None:
        if not self.running or tick.symbol not in self.strategies:
            return
        price = float(tick.ltp)
        self.last_price[tick.symbol] = price
        sig = await self.strategies[tick.symbol].on_tick(tick)
        if sig is not None:
            await self.handle_signal(sig, price)
        closed = self.broker.on_price(tick.symbol, price, self.clock.now())   # resting broker-side stop
        if closed:
            self._strategy_flat(tick.symbol)
            await self._emit({"type": "PAPER_EXIT", "trade": closed.__dict__})

    # ------------------------------------------------------------------ orders out

    def entry_block_reason(self, symbol: Optional[str] = None) -> Optional[str]:
        if dev_state.trading_halted:
            return f"trading halted ({dev_state.halt_reason or 'kill switch'})"
        day_pnl = self.day_pnl()
        if day_pnl <= -self.max_daily_loss:
            return f"daily loss limit: ₹{day_pnl:,.0f} ≤ −₹{self.max_daily_loss:,.0f}"
        if self.entries_today >= self.max_trades_per_day:
            return f"max {self.max_trades_per_day} trades per day reached"
        if len(self.broker.positions) >= self.max_open_positions:
            return f"max {self.max_open_positions} open positions"
        if self.events is not None and symbol is not None:
            return self.events.block_reason(symbol, self.clock.now().date())
        return None

    def day_pnl(self) -> float:
        return sum(t.net_pnl for t in self.broker.trades) + self.broker.unrealized(self.last_price)

    async def handle_signal(self, sig: Signal, ltp: float) -> None:
        now = self.clock.now()
        is_entry = sig.action in ("BUY", "SELL")
        if is_entry:
            why = self.entry_block_reason(sig.symbol)
            if why:
                self.blocked.append({"time": now.isoformat(), "symbol": sig.symbol, "action": sig.action, "reason": why})
                await self._notify(sig, OrderStatus.REJECTED, ltp)
                await self._emit({"type": "PAPER_BLOCKED", "symbol": sig.symbol, "action": sig.action, "reason": why})
                return
        res = self.broker.execute(sig, ltp, now)
        if res.status == "FILLED":
            if is_entry:
                self.entries_today += 1
            await self._notify(sig, OrderStatus.FILLED, res.fill_price or ltp)
            await self._emit({"type": "PAPER_EXIT" if res.closed else "PAPER_ENTRY", "symbol": sig.symbol,
                              "action": sig.action, "price": res.fill_price, "reason": sig.reason,
                              "trade": res.closed.__dict__ if res.closed else None})
        elif res.status == "REJECTED":
            self.blocked.append({"time": now.isoformat(), "symbol": sig.symbol, "action": sig.action, "reason": res.reason})
            await self._notify(sig, OrderStatus.REJECTED, ltp)

    def _strategy_flat(self, symbol: str) -> None:
        strat = self.strategies.get(symbol)
        if strat is not None:
            strat.on_position_closed()

    async def _notify(self, sig: Signal, status: OrderStatus, price: float) -> None:
        strat = self.strategies.get(sig.symbol)
        if strat is None:
            return
        order = Order(id=uuid.uuid4(), client_order_id=f"PAPER-{uuid.uuid4().hex[:8]}", symbol=sig.symbol,
                      exchange="NSE", order_type=OrderType.MARKET,
                      transaction_type=TransactionType.BUY if sig.action in ("BUY", "EXIT_SHORT") else TransactionType.SELL,
                      quantity=Decimal(str(sig.quantity)),
                      price=sig.price if sig.price is not None else Decimal(str(round(price, 4))),
                      average_price=Decimal(str(round(price, 4))), status=status, user_id=uuid.uuid4())
        await strat.on_order_update(order)

    async def _emit(self, event: dict) -> None:
        if self.on_event:
            try:
                await self.on_event(event)
            except Exception as e:
                logger.warning("paper event broadcast failed", error=str(e))

    # ------------------------------------------------------------------ status

    def status(self) -> dict:
        return {
            "mode": "paper",
            "running": self.running,
            "symbols": self.symbols,
            "dropped_symbols": self.dropped,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "last_poll": self.last_poll.isoformat() if self.last_poll else None,
            "entries_today": self.entries_today,
            "limits": {"max_trades_per_day": self.max_trades_per_day, "max_daily_loss": self.max_daily_loss,
                       "max_open_positions": self.max_open_positions},
            "day_pnl": round(self.day_pnl(), 2),
            "entry_block": self.entry_block_reason(),
            "market_event_today": (self.events.market.get(self.clock.now().date()) if self.events else None),
            "blocked_recent": list(self.blocked)[-10:],
            "errors_recent": list(self.errors)[-10:],
            **self.broker.snapshot(self.last_price),
        }
