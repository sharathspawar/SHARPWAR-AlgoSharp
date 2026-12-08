"""
Placing exit orders on Kite in a way SEBI's retail-algo rules (in force since 1 Apr 2026) and
Kite accept, and finding out whether they actually executed.

Why this exists (docs/research/india-market.md §3):
  * Kite rejects MARKET / SL-M orders without `market_protection`. We send -1 (Kite's
    automatic protection, MARKET_PROTECTION_AUTO), so an exit can never be rejected for that.
  * Order endpoints only accept requests from the client's registered static IP. That cannot
    be fixed in code; an IP rejection is reported plainly so it isn't mistaken for anything else.
  * Kite allows 10 orders/second. Bulk actions (the kill switch) are paced below that.
  * place_order returning an order id only means Kite *accepted the request*. The order can
    still be REJECTED or CANCELLED by the exchange/RMS a moment later, so we read the order's
    history until it reaches a final state (or time out and say so).
"""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import Any, Optional

import structlog

logger = structlog.get_logger()

MARKET_PROTECTION_AUTO = -1          # kiteconnect.KiteConnect.MARKET_PROTECTION_AUTO
MIN_SECONDS_BETWEEN_ORDERS = 0.125   # ≤ 8 orders/sec, under Kite's 10/sec
CONFIRM_TIMEOUT_S = 5.0
CONFIRM_POLL_S = 0.5

FINAL_OK = {"COMPLETE"}
FINAL_BAD = {"REJECTED", "CANCELLED"}

_last_order_at = 0.0
_pace_lock = asyncio.Lock()


@dataclass
class OrderOutcome:
    order_id: Optional[str]
    status: str                 # COMPLETE / REJECTED / CANCELLED / PENDING / FAILED_TO_PLACE
    message: str = ""
    filled_qty: int = 0
    average_price: Optional[float] = None

    @property
    def executed(self) -> bool:
        return self.status == "COMPLETE"


def explain_error(err: Exception) -> str:
    """Turn common Kite errors into something a trader can act on."""
    text = str(err)
    low = text.lower()
    if "ip" in low and ("whitelist" in low or "registered" in low or "static" in low or "not allowed" in low):
        return f"Kite refused the order from this machine's IP. Register this server's static IP in the Kite developer console. ({text})"
    if "market protection" in low or "market_protection" in low:
        return f"Kite rejected the market order's protection setting. ({text})"
    if "token" in low and ("invalid" in low or "expired" in low):
        return f"Kite session expired: log in again to refresh the access token. ({text})"
    if "too many" in low or "rate" in low:
        return f"Kite rate limit hit. ({text})"
    return text


async def _pace() -> None:
    global _last_order_at
    async with _pace_lock:
        wait = MIN_SECONDS_BETWEEN_ORDERS - (time.monotonic() - _last_order_at)
        if wait > 0:
            await asyncio.sleep(wait)
        _last_order_at = time.monotonic()


async def _call(fn, **kw) -> Any:
    return await asyncio.get_running_loop().run_in_executor(None, lambda: fn(**kw))


async def confirm(kite: Any, order_id: str, timeout_s: float = CONFIRM_TIMEOUT_S) -> OrderOutcome:
    """Poll the order's history until it is COMPLETE / REJECTED / CANCELLED or the timeout passes."""
    deadline = time.monotonic() + timeout_s
    last = None
    while True:
        try:
            history = await _call(kite.order_history, order_id=order_id)
            if history:
                last = history[-1]
                status = str(last.get("status", "")).upper()
                if status in FINAL_OK | FINAL_BAD:
                    return OrderOutcome(order_id, status, last.get("status_message") or "",
                                        int(last.get("filled_quantity") or 0), last.get("average_price"))
        except Exception as e:  # history lookup failing is not proof the order failed
            logger.warning("Kite order_history failed", order_id=order_id, error=str(e))
        if time.monotonic() >= deadline:
            status = str((last or {}).get("status", "UNKNOWN")).upper()
            return OrderOutcome(order_id, "PENDING",
                                f"still {status} after {timeout_s:.0f}s: check the order book",
                                int((last or {}).get("filled_quantity") or 0))
        await asyncio.sleep(CONFIRM_POLL_S)


async def place_market_exit(kite: Any, *, exchange: str, tradingsymbol: str, transaction_type: str,
                            quantity: int, product: str, tag: str,
                            confirm_timeout_s: float = CONFIRM_TIMEOUT_S) -> OrderOutcome:
    """MARKET exit with automatic market protection, paced, then confirmed."""
    await _pace()
    try:
        order_id = await _call(
            kite.place_order,
            variety="regular", exchange=exchange, tradingsymbol=tradingsymbol,
            transaction_type=transaction_type, quantity=int(quantity), product=product,
            order_type="MARKET", validity="DAY", tag=tag[:20],
            market_protection=MARKET_PROTECTION_AUTO,
        )
    except Exception as e:
        return OrderOutcome(None, "FAILED_TO_PLACE", explain_error(e))
    outcome = await confirm(kite, str(order_id), confirm_timeout_s)
    if outcome.status != "COMPLETE":
        logger.error("Kite exit not confirmed", symbol=tradingsymbol, order_id=order_id,
                     status=outcome.status, message=outcome.message)
    return outcome


async def cancel(kite: Any, *, variety: str, order_id: str, parent_order_id: Optional[str] = None) -> Optional[str]:
    """Cancel, paced. Returns None on success or an explained error message."""
    await _pace()
    try:
        await _call(kite.cancel_order, variety=variety, order_id=order_id, parent_order_id=parent_order_id)
        return None
    except Exception as e:
        return explain_error(e)
