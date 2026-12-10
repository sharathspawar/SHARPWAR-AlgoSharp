"""
Position Monitor — tick-level SL/Target enforcer.

On every price tick, checks each monitored trade against its SL and target and,
when either is breached, closes the position with a MARKET order on the
opposite side (SELL to close a long, BUY to close a short) using the trade's
own exchange and product. Exits go through app/services/oms/kite_exec.py: Kite's automatic
market protection (required under SEBI's retail-algo rules), pacing, and a check of the
order's final status, so an exit is only booked once Kite reports it COMPLETE. Places real orders through KiteConnect when a Kite
token is set; otherwise the exit is paper-logged only.

Safety rules:
- A trade is validated when registered: qty > 0 and, for a long, sl < entry < target;
  for a short, target < entry < sl. A bad bracket would otherwise exit at once.
- One active trade per symbol; a second registration for the same symbol is refused
  rather than silently replacing (and un-protecting) the first.
- If the broker rejects the exit, the trade stays listed with status EXIT_FAILED and an
  EXIT_FAILED event is broadcast. It is NOT retried automatically: an order that failed
  ambiguously may still have filled, and a blind retry could double the exit.
"""

import asyncio
import os
import time
from typing import Dict, Optional

import structlog
from kiteconnect import KiteConnect

from app.core.config import settings
from app.core.dev_state import dev_state
from app.services.websocket_manager import ws_manager
from app.services.oms.kite_exec import place_market_exit

logger = structlog.get_logger()

SIDES = ("BUY", "SELL")
STATUS_ACTIVE = "ACTIVE"
STATUS_EXITING = "EXITING"
STATUS_EXIT_FAILED = "EXIT_FAILED"
STATUS_EXIT_PENDING = "EXIT_PENDING"   # Kite accepted the exit but it had not executed when we stopped checking


class TradeRegistrationError(ValueError):
    """A trade was refused for monitoring (bad bracket, bad side, duplicate symbol)."""


def validate_bracket(side: str, qty: int, entry: float, sl: float, target: float) -> None:
    if side not in SIDES:
        raise TradeRegistrationError(f"side must be BUY or SELL, got {side!r}")
    if qty <= 0:
        raise TradeRegistrationError(f"qty must be positive, got {qty}")
    if min(entry, sl, target) <= 0:
        raise TradeRegistrationError("entry, sl and target must be positive")
    if side == "BUY" and not (sl < entry < target):
        raise TradeRegistrationError(f"long trade needs sl < entry < target (got sl={sl}, entry={entry}, target={target})")
    if side == "SELL" and not (target < entry < sl):
        raise TradeRegistrationError(f"short trade needs target < entry < sl (got target={target}, entry={entry}, sl={sl})")


def register_trade(
    trade_id: str,
    symbol: str,
    qty: int,
    entry: float,
    sl: float,
    target: float,
    side: str = "BUY",
    order_tag: str = "",
    exchange: str = "NSE",
    product: str = "MIS",
) -> Dict:
    """Register a live trade for tick-level monitoring. Raises TradeRegistrationError."""
    side = side.upper()
    validate_bracket(side, qty, entry, sl, target)
    existing = dev_state.monitored_trades.get(symbol)
    if existing is not None:
        raise TradeRegistrationError(
            f"{symbol} is already monitored (trade {existing['trade_id']}, status {existing['status']}); close it first"
        )
    trade = {
        "trade_id": trade_id,
        "symbol": symbol,
        "qty": qty,
        "entry": entry,
        "sl": sl,
        "target": target,
        "side": side,
        "exchange": exchange,
        "product": product,
        "order_tag": order_tag,
        "status": STATUS_ACTIVE,
        "triggered": False,
        "registered_at": time.time(),
    }
    dev_state.monitored_trades[symbol] = trade
    logger.info("Trade registered for monitoring",
                trade_id=trade_id, symbol=symbol, side=side,
                entry=entry, sl=sl, target=target, qty=qty)
    return trade


def deregister_trade(symbol: str):
    """Remove a trade from monitoring (after exit or manual close)."""
    removed = dev_state.monitored_trades.pop(symbol, None)
    if removed:
        logger.info("Trade deregistered", symbol=symbol, trade_id=removed.get("trade_id"))


def exit_reason(trade: Dict, ltp: float) -> Optional[str]:
    """SL_HIT / TARGET_HIT for this tick, or None. Direction depends on the trade's side."""
    if trade["side"] == "SELL":
        if ltp >= trade["sl"]:
            return "SL_HIT"
        if ltp <= trade["target"]:
            return "TARGET_HIT"
        return None
    if ltp <= trade["sl"]:
        return "SL_HIT"
    if ltp >= trade["target"]:
        return "TARGET_HIT"
    return None


def trade_pnl(trade: Dict, exit_price: float) -> float:
    direction = 1 if trade["side"] == "BUY" else -1
    return round((exit_price - trade["entry"]) * trade["qty"] * direction, 2)


def _append_trade_log(line: str) -> None:
    """Best effort: a log failure must never stop an exit."""
    try:
        path = settings.TRADE_LOG_PATH
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {line}\n")
    except OSError as e:
        logger.error("Trade log write failed", path=settings.TRADE_LOG_PATH, error=str(e))


async def _place_exit_order(kite: Optional[KiteConnect], trade: Dict, reason: str, ltp: float):
    """Close the trade with a MARKET order on the opposite side."""
    symbol = trade["symbol"]
    qty = trade["qty"]
    trade_id = trade["trade_id"]
    exit_side = "SELL" if trade["side"] == "BUY" else "BUY"
    pnl = trade_pnl(trade, ltp)  # estimate at the trigger price; the fill may differ

    log_line = (
        f"[EXIT] {symbol} | side={trade['side']} exit={exit_side} | reason={reason} | ltp={ltp} | "
        f"entry={trade['entry']} | sl={trade['sl']} | target={trade['target']} | "
        f"qty={qty} | est_pnl=₹{pnl}"
    )

    failed: Optional[str] = None
    pending: Optional[str] = None
    order_id = None
    if kite:
        outcome = await place_market_exit(
            kite, exchange=trade.get("exchange", "NSE"), tradingsymbol=symbol,
            transaction_type=exit_side, quantity=qty, product=trade.get("product", "MIS"),
            tag=f"APEX_{reason[:4].upper()}",
        )
        order_id = outcome.order_id
        log_line += f" | kite_order_id={order_id} | status={outcome.status}"
        if outcome.executed:
            if outcome.average_price:
                pnl = trade_pnl(trade, float(outcome.average_price))   # book the actual fill
                log_line += f" | fill={outcome.average_price} | pnl=₹{pnl}"
            logger.info("Exit order executed", symbol=symbol, reason=reason, exit_side=exit_side,
                        order_id=order_id, pnl=pnl)
        elif outcome.status == "PENDING":
            pending = outcome.message
            log_line += f" | PENDING={outcome.message}"
        else:
            failed = f"{outcome.status}: {outcome.message}"
            log_line += f" | ORDER_FAILED={failed}"
            logger.error("Exit order failed — position still open", symbol=symbol, exit_side=exit_side, error=failed)
    else:
        log_line += " | DEV_MODE=no_real_order"
        logger.warning("DEV MODE — exit logged but no real order placed", symbol=symbol, reason=reason)

    _append_trade_log(log_line)

    if pending:
        # Accepted by Kite but not executed within the confirm window. Not booked, not retried.
        trade["status"] = STATUS_EXIT_PENDING
        trade["exit_order_id"] = order_id
        await ws_manager.broadcast_trade_event({
            "type": "EXIT_PENDING", "symbol": symbol, "trade_id": trade_id, "reason": reason,
            "exit_side": exit_side, "ltp": ltp, "order_id": order_id, "message": pending,
            "timestamp": time.time(),
        })
        return

    if failed:
        # Keep it visible; do not retry automatically (see module docstring).
        trade["status"] = STATUS_EXIT_FAILED
        trade["exit_error"] = failed
        await ws_manager.broadcast_trade_event({
            "type": "EXIT_FAILED",
            "symbol": symbol,
            "trade_id": trade_id,
            "reason": reason,
            "exit_side": exit_side,
            "ltp": ltp,
            "error": failed,
            "timestamp": time.time(),
        })
        return

    deregister_trade(symbol)
    await ws_manager.broadcast_trade_event({
        "type": "EXIT",
        "symbol": symbol,
        "trade_id": trade_id,
        "reason": reason,
        "exit_side": exit_side,
        "ltp": ltp,
        "pnl": pnl,
        "order_id": order_id,
        "timestamp": time.time(),
    })
    dev_state.daily_pnl = round(dev_state.daily_pnl + pnl, 2)


def _kite_client() -> Optional[KiteConnect]:
    """A Kite client for real orders, or None (paper/dev). None unless LIVE_TRADING_ENABLED is true."""
    if not settings.LIVE_TRADING_ENABLED:
        return None
    if not (dev_state.kite_api_key and dev_state.kite_access_token):
        return None
    try:
        kite = KiteConnect(api_key=dev_state.kite_api_key)
        kite.set_access_token(dev_state.kite_access_token)
        return kite
    except Exception as e:
        logger.error("KiteConnect init failed", error=str(e))
        return None


async def on_tick(symbol: str, ltp: float):
    """
    Called on every price update. Checks SL/Target for the symbol.
    This is the hot path — keep it fast.
    """
    trade = dev_state.monitored_trades.get(symbol)
    if not trade or trade["triggered"]:
        return

    reason = exit_reason(trade, ltp)
    if reason:
        trade["triggered"] = True  # prevent double-fire while the exit is in flight
        trade["status"] = STATUS_EXITING
        await _place_exit_order(_kite_client(), trade, reason, ltp)


async def on_angel_tick(tick) -> None:
    """
    Callback wired to AngelFeed. Called on every tick from Angel WebSocket or REST poller.
    Updates price store, broadcasts to Apex dashboard, checks SL/target.
    """
    symbol = tick.symbol
    ltp = float(tick.ltp)
    dev_state.prices[symbol] = ltp

    prev_close = float(tick.close) if tick.close else ltp
    change_pct = ((ltp - prev_close) / prev_close * 100) if prev_close else 0
    await ws_manager.broadcast_tick(symbol, ltp, round(change_pct, 2))
    await on_tick(symbol, ltp)
    from app.services.trading import runtime as trading_runtime  # late import: avoids a cycle
    await trading_runtime.on_tick(tick)


async def start_kite_tick_poller(interval_seconds: float = 1.0):
    """
    Kite REST poller — kept as fallback when Angel feed is not authenticated.
    Angel WebSocket is the primary path; this runs only if no Angel session exists.
    """
    from app.services.data_ingestion.angel_feed import angel_feed
    logger.info("Position monitor: Kite fallback poller started")

    while True:
        try:
            # Skip Kite polling if Angel feed is handling ticks
            if dev_state.angel_authenticated:
                await asyncio.sleep(interval_seconds)
                continue

            monitored_symbols = list(dev_state.monitored_trades.keys())
            if monitored_symbols and dev_state.kite_api_key and dev_state.kite_access_token:
                kite = KiteConnect(api_key=dev_state.kite_api_key)
                kite.set_access_token(dev_state.kite_access_token)
                instruments = [f"NSE:{s}" for s in monitored_symbols]
                ltp_data = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: kite.ltp(instruments)
                )
                for inst_key, val in ltp_data.items():
                    symbol = inst_key.replace("NSE:", "")
                    ltp = val["last_price"]
                    dev_state.prices[symbol] = ltp
                    await ws_manager.broadcast_tick(symbol, ltp, 0)
                    await on_tick(symbol, ltp)
            elif monitored_symbols:
                logger.debug("No data feed active — set Angel or Kite credentials")

        except Exception as e:
            logger.warning("Kite fallback poller error", error=str(e))

        await asyncio.sleep(interval_seconds)
