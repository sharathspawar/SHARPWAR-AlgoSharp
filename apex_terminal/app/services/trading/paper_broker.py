"""
Paper broker: fills strategy orders against live prices without touching a real account.

It behaves the way the Kite broker will once real orders are switched on, so paper results
carry over:
  * MARKET orders fill at the latest live price plus adverse slippage.
  * NSE charges per order (app/services/backtest/costs.py), same as the backtester.
  * Each entry's stop-loss is held as a RESTING BROKER-SIDE STOP (an SL-M order at Zerodha in
    live mode). The stop fires on the price feed even if the strategy never sends an exit, so
    protection does not depend on the app or the laptop staying up.
  * Capital check: notional ≤ capital × leverage (MIS brokers allow up to 5×).
Every fill is appended to a JSONL trade log.
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Dict, List, Optional

import structlog

from app.schemas.strategy import Signal
from app.services.backtest.costs import order_charges

logger = structlog.get_logger()


@dataclass
class PaperPosition:
    symbol: str
    direction: str          # LONG / SHORT
    qty: int
    entry_price: float
    entry_time: datetime
    stop: Optional[float]   # resting broker-side stop
    target: Optional[float]
    charges: float
    reason: str = ""


@dataclass
class PaperTrade:
    symbol: str
    direction: str
    qty: int
    entry_time: str
    entry_price: float
    exit_time: str
    exit_price: float
    exit_reason: str
    gross_pnl: float
    charges: float
    net_pnl: float
    entry_reason: str = ""


@dataclass
class ExecResult:
    status: str             # FILLED / REJECTED / IGNORED
    fill_price: Optional[float] = None
    reason: str = ""
    closed: Optional[PaperTrade] = None


@dataclass
class PaperBroker:
    capital: float = 10_000.0
    leverage: float = 5.0
    slippage_bps: float = 3.0
    product: str = "MIS"
    log_path: Optional[str] = None
    realized_pnl: float = 0.0
    positions: Dict[str, PaperPosition] = field(default_factory=dict)
    trades: List[PaperTrade] = field(default_factory=list)

    # ------------------------------------------------------------------ orders

    def execute(self, sig: Signal, ltp: float, now: datetime) -> ExecResult:
        pos = self.positions.get(sig.symbol)
        if sig.action in ("EXIT_LONG", "EXIT_SHORT"):
            want = "LONG" if sig.action == "EXIT_LONG" else "SHORT"
            if pos is None or pos.direction != want:
                return ExecResult("IGNORED", reason="no matching position")
            closed = self._close(pos, ltp, now, sig.reason or sig.action)
            return ExecResult("FILLED", closed.exit_price, closed=closed)

        if sig.action not in ("BUY", "SELL"):
            return ExecResult("IGNORED", reason=f"action {sig.action}")
        if pos is not None:
            return ExecResult("REJECTED", reason=f"already {pos.direction} {sig.symbol}")
        if sig.action == "SELL" and self.product == "CNC":
            return ExecResult("REJECTED", reason="short not allowed in CNC")
        qty = int(sig.quantity)
        side = sig.action
        fill = self._slip(ltp, side)
        notional = fill * qty
        if qty <= 0:
            return ExecResult("REJECTED", reason="quantity 0")
        used = sum(p.entry_price * p.qty for p in self.positions.values())
        limit = (self.capital + self.realized_pnl) * self.leverage
        if used + notional > limit:
            return ExecResult("REJECTED", reason=f"insufficient margin: ₹{used + notional:,.0f} > ₹{limit:,.0f}")
        ch = order_charges(side, notional, self.product).total
        self.positions[sig.symbol] = PaperPosition(
            symbol=sig.symbol, direction="LONG" if side == "BUY" else "SHORT", qty=qty,
            entry_price=fill, entry_time=now,
            stop=float(sig.sl_price) if sig.sl_price is not None else None,
            target=float(sig.target_price) if sig.target_price is not None else None,
            charges=ch, reason=(sig.reason or "")[:200])
        logger.info("PAPER entry", symbol=sig.symbol, side=side, qty=qty, fill=round(fill, 2), stop=sig.sl_price)
        return ExecResult("FILLED", fill)

    def on_price(self, symbol: str, price: float, now: datetime) -> Optional[PaperTrade]:
        """Trigger the resting broker-side stop if the price crosses it."""
        pos = self.positions.get(symbol)
        if pos is None or pos.stop is None:
            return None
        hit = price <= pos.stop if pos.direction == "LONG" else price >= pos.stop
        if not hit:
            return None
        return self._close(pos, price, now, "BROKER_STOP")

    def square_off_all(self, prices: Dict[str, float], now: datetime, reason: str) -> List[PaperTrade]:
        out = []
        for sym, pos in list(self.positions.items()):
            px = prices.get(sym, pos.entry_price)
            out.append(self._close(pos, px, now, reason))
        return out

    # ------------------------------------------------------------------ state

    def unrealized(self, prices: Dict[str, float]) -> float:
        total = 0.0
        for sym, p in self.positions.items():
            px = prices.get(sym, p.entry_price)
            total += (px - p.entry_price) * p.qty * (1 if p.direction == "LONG" else -1)
        return total

    def snapshot(self, prices: Dict[str, float]) -> dict:
        return {
            "capital": self.capital,
            "realized_pnl": round(self.realized_pnl, 2),
            "unrealized_pnl": round(self.unrealized(prices), 2),
            "open_positions": [{
                **{k: v for k, v in asdict(p).items() if k != "entry_time"},
                "entry_time": p.entry_time.isoformat(),
                "ltp": prices.get(s),
                "unrealized": round((prices.get(s, p.entry_price) - p.entry_price) * p.qty * (1 if p.direction == "LONG" else -1), 2),
            } for s, p in self.positions.items()],
            "trades": [asdict(t) for t in self.trades[-200:]],
        }

    def new_day(self) -> None:
        self.trades = []

    # ------------------------------------------------------------------ internals

    def _slip(self, price: float, side: str) -> float:
        s = self.slippage_bps / 1e4
        return price * (1 + s) if side == "BUY" else price * (1 - s)

    def _close(self, pos: PaperPosition, price: float, now: datetime, reason: str) -> PaperTrade:
        side = "SELL" if pos.direction == "LONG" else "BUY"
        fill = self._slip(price, side)
        ch_exit = order_charges(side, fill * pos.qty, self.product).total
        gross = (fill - pos.entry_price) * pos.qty * (1 if pos.direction == "LONG" else -1)
        charges = pos.charges + ch_exit
        trade = PaperTrade(
            symbol=pos.symbol, direction=pos.direction, qty=pos.qty,
            entry_time=pos.entry_time.isoformat(), entry_price=round(pos.entry_price, 4),
            exit_time=now.isoformat(), exit_price=round(fill, 4), exit_reason=reason,
            gross_pnl=round(gross, 2), charges=round(charges, 2), net_pnl=round(gross - charges, 2),
            entry_reason=pos.reason)
        del self.positions[pos.symbol]
        self.trades.append(trade)
        self.realized_pnl += trade.net_pnl
        self._log(trade)
        logger.info("PAPER exit", symbol=pos.symbol, reason=reason, net_pnl=trade.net_pnl)
        return trade

    def _log(self, trade: PaperTrade) -> None:
        if not self.log_path:
            return
        try:
            os.makedirs(os.path.dirname(self.log_path) or ".", exist_ok=True)
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps({"mode": "paper", **asdict(trade)}) + "\n")
        except OSError as e:
            logger.error("Paper trade log write failed", error=str(e))
