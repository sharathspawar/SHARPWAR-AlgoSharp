"""
Emergency kill switch: stop the app trading and flatten the broker account.

Order of operations matters:
1. Halt: refuse new orders and new monitored trades.
2. Stop the position monitor (deregister every trade) so its SL/target exits cannot
   fire on top of the square-off and double an exit.
3. Cancel every pending broker order first, so a resting SL or limit cannot fill
   after the square-off and open a new position.
4. Square off every non-zero net position with a MARKET order on the opposite side,
   keeping its exchange and product, with Kite's automatic market protection (required under
   SEBI's retail-algo rules; plain MARKET orders are rejected), paced under 10 orders/s.
5. Confirm each exit's final status at Kite. Only COMPLETE counts as squared off; orders
   still open after the confirm window are reported as pending, rejections as failures.

Holdings (CNC delivery stock bought on earlier days) are not sold.
Each broker call is reported individually; one failure does not stop the rest.
Without a Kite token nothing at the broker is touched, and the report says so.
"""

import asyncio
import time
from typing import Any, Callable, Dict, List, Optional

import structlog

from app.core.dev_state import dev_state
from app.services.oms import kite_exec

logger = structlog.get_logger()

# Kite statuses of an order that can still fill.
PENDING_STATUSES = {
    "OPEN", "TRIGGER PENDING", "OPEN PENDING", "MODIFY PENDING", "VALIDATION PENDING",
    "PUT ORDER REQ RECEIVED", "AMO REQ RECEIVED", "MODIFY VALIDATION PENDING",
}


async def _call(fn: Callable, **kw) -> Any:
    return await asyncio.get_running_loop().run_in_executor(None, lambda: fn(**kw))


async def kill_all(kite: Optional[Any], reason: str = "manual") -> Dict:
    dev_state.trading_halted = True
    dev_state.halt_reason = reason

    stopped = sorted(dev_state.monitored_trades.keys())
    dev_state.monitored_trades.clear()

    report: Dict[str, Any] = {
        "halted": True,
        "reason": reason,
        "timestamp": time.time(),
        "broker_connected": kite is not None,
        "monitoring_stopped": stopped,
        "cancelled": [],
        "squared_off": [],     # confirmed COMPLETE at Kite
        "pending": [],         # accepted by Kite, not executed within the confirm window
        "failures": [],
    }

    if kite is None:
        dev_state.positions.clear()
        report["message"] = "Trading halted. No broker connected: nothing at the broker was changed."
        dev_state.last_kill_report = report
        logger.warning("Kill switch: halted, no broker connected")
        return report

    # Cancel pending orders.
    try:
        orders: List[Dict] = await _call(kite.orders)
    except Exception as e:
        orders = []
        report["failures"].append({"step": "list_orders", "error": str(e)})
    for o in orders:
        if o.get("status") not in PENDING_STATUSES:
            continue
        err = await kite_exec.cancel(kite, variety=o.get("variety", "regular"), order_id=o["order_id"],
                                     parent_order_id=o.get("parent_order_id"))
        if err is None:
            report["cancelled"].append({"order_id": o["order_id"], "symbol": o.get("tradingsymbol")})
        else:
            report["failures"].append({"step": "cancel", "order_id": o.get("order_id"),
                                       "symbol": o.get("tradingsymbol"), "error": err})

    # Square off net positions: place every exit first (paced under Kite's 10/s), then confirm
    # them together, so one slow confirmation doesn't delay the others.
    try:
        positions: List[Dict] = (await _call(kite.positions)).get("net", [])
    except Exception as e:
        positions = []
        report["failures"].append({"step": "list_positions", "error": kite_exec.explain_error(e)})
    placed = []
    for p in positions:
        qty = int(p.get("quantity") or 0)
        if qty == 0:
            continue
        side = "SELL" if qty > 0 else "BUY"
        info = {"symbol": p["tradingsymbol"], "exchange": p["exchange"], "product": p["product"],
                "side": side, "qty": abs(qty)}
        outcome = await kite_exec.place_market_exit(
            kite, exchange=p["exchange"], tradingsymbol=p["tradingsymbol"], transaction_type=side,
            quantity=abs(qty), product=p["product"], tag="APEX_KILL", confirm_timeout_s=0)
        if outcome.order_id is None:
            report["failures"].append({"step": "square_off", **info, "error": outcome.message})
        else:
            placed.append((info, outcome))

    async def settle(info, outcome):
        if outcome.status in ("COMPLETE", "REJECTED", "CANCELLED"):
            return info, outcome
        return info, await kite_exec.confirm(kite, outcome.order_id)

    for info, outcome in await asyncio.gather(*(settle(i, o) for i, o in placed)):
        row = {**info, "order_id": outcome.order_id, "status": outcome.status}
        if outcome.executed:
            report["squared_off"].append({**row, "average_price": outcome.average_price})
        elif outcome.status == "PENDING":
            report["pending"].append({**row, "message": outcome.message})
        else:
            report["failures"].append({"step": "square_off", **row, "error": outcome.message})

    n_fail, n_pend = len(report["failures"]), len(report["pending"])
    report["message"] = (
        f"Trading halted. Cancelled {len(report['cancelled'])} order(s), "
        f"{len(report['squared_off'])} position(s) confirmed closed"
        + (f", {n_pend} exit(s) NOT YET EXECUTED" if n_pend else "")
        + (f", {n_fail} FAILED" if n_fail else "")
        + (": check the broker now." if (n_fail or n_pend) else ".")
    )
    dev_state.last_kill_report = report
    (logger.error if (n_fail or n_pend) else logger.warning)(
        "Kill switch executed", **{k: report[k] for k in ("cancelled", "squared_off", "pending", "failures")})
    return report


def resume_trading() -> None:
    dev_state.trading_halted = False
    dev_state.halt_reason = None
    logger.warning("Trading resumed after kill switch")
