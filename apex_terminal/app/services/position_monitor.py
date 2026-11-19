"""
Position Monitor — tick-level SL/Target enforcer.

On every price tick, checks all monitored trades against their SL and target.
Fires a SELL MARKET exit order instantly when either is breached.
Integrates with ZerodhaConnector for real exits, falls back to paper log in dev mode.
"""

import asyncio
import time
import structlog
from typing import Dict, Optional
from kiteconnect import KiteConnect

from app.core.dev_state import dev_state
from app.services.websocket_manager import ws_manager

logger = structlog.get_logger()


def register_trade(
    trade_id: str,
    symbol: str,
    qty: int,
    entry: float,
    sl: float,
    target: float,
    side: str = "BUY",
    order_tag: str = "",
):
    """Register a live trade for tick-level monitoring."""
    dev_state.monitored_trades[symbol] = {
        "trade_id": trade_id,
        "symbol": symbol,
        "qty": qty,
        "entry": entry,
        "sl": sl,
        "target": target,
        "side": side,
        "order_tag": order_tag,
        "triggered": False,
        "registered_at": time.time(),
    }
    logger.info("Trade registered for monitoring",
                trade_id=trade_id, symbol=symbol,
                entry=entry, sl=sl, target=target, qty=qty)


def deregister_trade(symbol: str):
    """Remove a trade from monitoring (after exit or manual close)."""
    removed = dev_state.monitored_trades.pop(symbol, None)
    if removed:
        logger.info("Trade deregistered", symbol=symbol, trade_id=removed.get("trade_id"))


async def _place_exit_order(kite: KiteConnect, trade: Dict, reason: str, ltp: float):
    """Place a SELL MARKET MIS exit order via KiteConnect."""
    symbol = trade["symbol"]
    qty = trade["qty"]
    trade_id = trade["trade_id"]
    pnl = round((ltp - trade["entry"]) * qty, 2)

    log_line = (
        f"[EXIT] {symbol} | reason={reason} | ltp={ltp} | "
        f"entry={trade['entry']} | sl={trade['sl']} | target={trade['target']} | "
        f"qty={qty} | pnl=₹{pnl}"
    )

    if kite:
        try:
            order_id = kite.place_order(
                variety=kite.VARIETY_REGULAR,
                exchange="NSE",
                tradingsymbol=symbol,
                transaction_type=kite.TRANSACTION_TYPE_SELL,
                quantity=qty,
                product=kite.PRODUCT_MIS,
                order_type=kite.ORDER_TYPE_MARKET,
                validity="DAY",
                tag=f"APEX_{reason[:4].upper()}",
            )
            log_line += f" | kite_order_id={order_id}"
            logger.info("Exit order placed", symbol=symbol, reason=reason, order_id=order_id, pnl=pnl)
        except Exception as e:
            log_line += f" | ORDER_FAILED={e}"
            logger.error("Exit order failed", symbol=symbol, error=str(e))
    else:
        log_line += " | DEV_MODE=no_real_order"
        logger.warning("DEV MODE — exit logged but no real order placed", symbol=symbol, reason=reason)

    # Write to claudeTrade.log so Claude can also see it
    with open("/home/probots/claudeTrade.log", "a") as f:
        f.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S')} {log_line}\n")

    # Broadcast exit event to Apex dashboard
    await ws_manager.broadcast_trade_event({
        "type": "EXIT",
        "symbol": symbol,
        "trade_id": trade_id,
        "reason": reason,
        "ltp": ltp,
        "pnl": pnl,
        "timestamp": time.time(),
    })

    dev_state.daily_pnl = round(dev_state.daily_pnl + pnl, 2)


async def on_tick(symbol: str, ltp: float):
    """
    Called on every price update. Checks SL/Target for the symbol.
    This is the hot path — keep it fast.
    """
    trade = dev_state.monitored_trades.get(symbol)
    if not trade or trade["triggered"]:
        return

    sl = trade["sl"]
    target = trade["target"]
    reason: Optional[str] = None

    if ltp <= sl:
        reason = "SL_HIT"
    elif ltp >= target:
        reason = "TARGET_HIT"

    if reason:
        trade["triggered"] = True  # prevent double-fire
        deregister_trade(symbol)

        kite = None
        if dev_state.kite_api_key and dev_state.kite_access_token:
            try:
                kite = KiteConnect(api_key=dev_state.kite_api_key)
                kite.set_access_token(dev_state.kite_access_token)
            except Exception as e:
                logger.error("KiteConnect init failed", error=str(e))

        await _place_exit_order(kite, trade, reason, ltp)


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
