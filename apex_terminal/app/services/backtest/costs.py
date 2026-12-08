"""
Indian per-order charges for NSE equity (docs/research/india-market.md §1; Zerodha rates as of
Dec 2026, re-check before relying on them). Angel One intraday charges are the same at
₹1L order size; Angel delivery brokerage differs (min(₹20, 0.1%), floor ₹5).

Charges are computed per executed order on its actual notional, so entry and exit at
different prices are costed correctly. Slippage is modelled separately by the engine.
"""
from dataclasses import dataclass
from typing import Literal

Product = Literal["MIS", "CNC"]
Side = Literal["BUY", "SELL"]

GST = 0.18
SEBI_FEE = 1e-6            # ₹10 per crore
NSE_TXN = 0.0000307        # incl. IPFT, from 1 Mar 2026 (NSE/FA/73061)


@dataclass(frozen=True)
class ChargeBreakdown:
    brokerage: float
    stt: float
    exchange: float
    sebi: float
    stamp: float
    gst: float
    dp: float

    @property
    def total(self) -> float:
        return self.brokerage + self.stt + self.exchange + self.sebi + self.stamp + self.gst + self.dp


def order_charges(side: Side, notional: float, product: Product = "MIS") -> ChargeBreakdown:
    """Charges for ONE executed order of `notional` rupees."""
    notional = abs(float(notional))
    if product == "MIS":
        brokerage = min(20.0, 0.0003 * notional)
        stt = 0.00025 * notional if side == "SELL" else 0.0
        stamp = 0.00003 * notional if side == "BUY" else 0.0
        dp = 0.0
    elif product == "CNC":
        brokerage = 0.0
        stt = 0.001 * notional
        stamp = 0.00015 * notional if side == "BUY" else 0.0
        dp = 15.34 if side == "SELL" else 0.0       # per scrip per day, incl. GST
    else:
        raise ValueError(f"unknown product {product!r}")
    exchange = NSE_TXN * notional
    sebi = SEBI_FEE * notional
    gst = GST * (brokerage + exchange + sebi)
    return ChargeBreakdown(brokerage, stt, exchange, sebi, stamp, gst, dp)
