"""
Indian transaction costs per round trip (docs/research/india-market.md §1, Zerodha rates as of
Dec 2026; re-check before relying on them). Angel One intraday costs are identical at ₹1L size.

Returns the cost as a FRACTION of the position's notional (e.g. 0.000827 = 8.27 bp).
"""

GST = 0.18
SEBI = 1e-6           # ₹10 per crore, both sides
TXN_EQ = 0.0000307    # NSE transaction charge incl. IPFT, both sides


def mis_round_trip(notional: float) -> float:
    """Intraday (MIS) buy then sell of the same notional."""
    b = s = notional
    brok = min(20.0, 0.0003 * b) + min(20.0, 0.0003 * s)
    stt = 0.00025 * s
    txn = TXN_EQ * (b + s)
    sebi = SEBI * (b + s)
    stamp = 0.00003 * b
    gst = GST * (brok + txn + sebi)
    return (brok + stt + txn + sebi + stamp + gst) / notional


def cnc_round_trip(notional: float, dp_charge: float = 15.34) -> float:
    """Delivery (CNC) buy then sell; Zerodha delivery brokerage is ₹0; DP charge on the sell."""
    b = s = notional
    stt = 0.001 * (b + s)
    txn = TXN_EQ * (b + s)
    sebi = SEBI * (b + s)
    stamp = 0.00015 * b
    gst = GST * (txn + sebi)
    return (stt + txn + sebi + stamp + gst + dp_charge) / notional


if __name__ == "__main__":
    # Matches the worked example in docs/research/india-market.md: ₹82.68 on ₹1L intraday.
    print(f"MIS ₹1L round trip: ₹{mis_round_trip(1e5) * 1e5:.2f}")
    print(f"CNC ₹1L round trip: ₹{cnc_round_trip(1e5) * 1e5:.2f}")
