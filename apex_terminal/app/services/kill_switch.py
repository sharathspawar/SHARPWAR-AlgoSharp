"""
Emergency kill switch: stop the app trading and flatten the broker account.

Order of operations matters:
1. Halt: refuse new orders and new monitored trades.
2. Stop the position monitor (deregister every trade) so its SL/target exits cannot
   fire on top of the square-off and double an exit.
3. Cancel every pending broker order first, so a resting SL or limit cannot fill
   after the square-off and open a new position.
4. Square off every non-zero net position with a MARKET order on the opposite side,
   keeping its exchange and product.

Holdings (CNC delivery stock bought on earlier days) are not sold.
Each broker call is reported individually; one failure does not stop the rest.
Without a Kite token nothing at the broker is touched, and the report says so.
"""

import asyncio
import time
from typing import Any, Callable, Dict, List, Optional

import structlog

from app.core.dev_state import dev_state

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
        "squared_off": [],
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
        try:
            await _call(kite.cancel_order, variety=o.get("variety", "regular"), order_id=o["order_id"],
                        parent_order_id=o.get("parent_order_id"))
            report["cancelled"].append({"order_id": o["order_id"], "symbol": o.get("tradingsymbol")})
        except Exception as e:
            report["failures"].append({"step": "cancel", "order_id": o.get("order_id"),
                                       "symbol": o.get("tradingsymbol"), "error": str(e)})

    # Square off net positions.
    try:
        positions: List[Dict] = (await _call(kite.positions)).get("net", [])
    except Exception as e:
        positions = []
        report["failures"].append({"step": "list_positions", "error": str(e)})
    for p in positions:
        qty = int(p.get("quantity") or 0)
        if qty == 0:
            continue
        side = "SELL" if qty > 0 else "BUY"
        try:
            order_id = await _call(
                kite.place_order,
                variety="regular",
                exchange=p["exchange"],
                tradingsymbol=p["tradingsymbol"],
                transaction_type=side,
                quantity=abs(qty),
                product=p["product"],
                order_type="MARKET",
                validity="DAY",
                tag="APEX_KILL",
            )
            report["squared_off"].append({"symbol": p["tradingsymbol"], "exchange": p["exchange"],
                                          "product": p["product"], "side": side, "qty": abs(qty),
                                          "order_id": order_id})
        except Exception as e:
            report["failures"].append({"step": "square_off", "symbol": p.get("tradingsymbol"),
                                       "side": side, "qty": abs(qty), "error": str(e)})

    n_fail = len(report["failures"])
    report["message"] = (
        f"Trading halted. Cancelled {len(report['cancelled'])} order(s), "
        f"sent {len(report['squared_off'])} square-off order(s)"
        + (f", {n_fail} FAILED: check the broker now." if n_fail else ".")
    )
    dev_state.last_kill_report = report
    (logger.error if n_fail else logger.warning)("Kill switch executed", **{k: report[k] for k in ("cancelled", "squared_off", "failures")})
    return report


def resume_trading() -> None:
    dev_state.trading_halted = False
    dev_state.halt_reason = None
    logger.warning("Trading resumed after kill switch")
