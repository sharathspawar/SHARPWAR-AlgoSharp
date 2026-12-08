"""
Monthly paper portfolio for "Momentum 12-1 + market filter" (docs/experiments/2026-12-08-longterm.md).

Each month-end: rank the universe by 12-1 momentum (return from 252 to 21 sessions ago), hold the
top 10 equally, or hold cash when the equal-weight universe index is below its 200-day average.
Sell names that dropped out, buy new ones; continuing names are not re-weighted.

PAPER ONLY: this writes a ledger (data/paper_longterm.json), it does not place orders.
Fill prices are the latest close in the data (a proxy for the next open). Charges: CNC +
DP ₹15.34 per sell + 5 bp slippage, as in the backtest.

Usage:
  python fetch.py                       # refresh daily data first
  python rebalance.py --capital 10000   # first run creates the portfolio; later runs rebalance at month-ends
  python rebalance.py --show            # current holdings and value
"""
import argparse
import json
import math
import pathlib
from datetime import date

import pandas as pd

from longterm import K, SLIP, cnc_charges, load, scores

LEDGER = pathlib.Path(__file__).parent / "data" / "paper_longterm.json"


def latest_signal(close: pd.DataFrame):
    sc = scores(close)
    dates = close.index
    month_ends = dates[pd.Series(dates.month, index=dates).ne(pd.Series(dates.month, index=dates).shift(-1)).values]
    month_ends = [d for d in month_ends if d < dates[-1] or dates[-1].month != (dates[-1] + pd.Timedelta(days=1)).month]
    sig_d = month_ends[-1]
    s = sc["mom12_1"].loc[sig_d].dropna()
    elig = close.loc[:sig_d].iloc[-260:].notna().all()
    s = s[elig.reindex(s.index).fillna(False)].sort_values(ascending=False)
    regime_on = bool(sc["_regime"].loc[sig_d])
    ew = sc["_ew"]
    return sig_d, (list(s.index[:K]) if regime_on else []), regime_on, s, float(ew.loc[sig_d] / ew.loc[:sig_d].iloc[-200:].mean() - 1)


def value(ledger, px):
    return ledger["cash"] + sum(h["qty"] * float(px.get(sym, h["cost"])) for sym, h in ledger["holdings"].items())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--capital", type=float, default=10_000)
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    close, _, factor = load()
    raw = close / factor                                   # actual traded prices for share counts
    px = raw.iloc[-1].dropna()
    asof = close.index[-1]
    sig_d, target, regime_on, ranks, regime_gap = latest_signal(close)

    ledger = json.loads(LEDGER.read_text()) if LEDGER.exists() else None
    if a.show and ledger:
        v = value(ledger, px)
        print(f"as of {asof.date()}: value ₹{v:,.0f} (start ₹{ledger['start_capital']:,.0f}, {100 * (v / ledger['start_capital'] - 1):+.2f}%), cash ₹{ledger['cash']:,.0f}")
        for sym, h in ledger["holdings"].items():
            p = float(px.get(sym, h["cost"]))
            print(f"  {sym:12s} {h['qty']:4d} @ ₹{h['cost']:,.2f} → ₹{p:,.2f}  {100 * (p / h['cost'] - 1):+.1f}%")
        return
    if ledger is None:
        ledger = {"strategy": "mom12_1_regime", "mode": "paper", "start_capital": a.capital, "cash": a.capital,
                  "started": str(asof.date()), "holdings": {}, "history": [], "last_signal": None}
    if ledger["last_signal"] == str(sig_d.date()):
        print(f"Already rebalanced for the {sig_d.date()} signal. Next rebalance after the next month-end.")
        return

    actions = []
    for sym in [s for s in list(ledger["holdings"]) if s not in target]:
        h = ledger["holdings"].pop(sym)
        fill = float(px[sym]) * (1 - SLIP)
        ch = cnc_charges("SELL", fill * h["qty"])
        ledger["cash"] += fill * h["qty"] - ch
        actions.append({"action": "SELL", "symbol": sym, "qty": h["qty"], "price": round(fill, 2), "charges": round(ch, 2),
                        "pnl": round((fill - h["cost"]) * h["qty"] - ch, 2)})
    new = [s for s in target if s not in ledger["holdings"] and s in px]
    if new:
        eq = value(ledger, px)
        slice_ = min(eq / K, ledger["cash"] / len(new))
        for sym in new:
            fill = float(px[sym]) * (1 + SLIP)
            qty = int(slice_ / (fill * 1.00125))
            if qty <= 0:
                actions.append({"action": "SKIP", "symbol": sym, "why": f"one share ₹{fill:,.0f} > slice ₹{slice_:,.0f}"})
                continue
            ch = cnc_charges("BUY", fill * qty)
            if fill * qty + ch > ledger["cash"]:
                continue
            ledger["cash"] -= fill * qty + ch
            ledger["holdings"][sym] = {"qty": qty, "cost": round(fill + ch / qty, 4), "bought": str(asof.date())}
            actions.append({"action": "BUY", "symbol": sym, "qty": qty, "price": round(fill, 2), "charges": round(ch, 2)})
    ledger["last_signal"] = str(sig_d.date())
    ledger["history"].append({"date": str(asof.date()), "signal": str(sig_d.date()), "regime_on": regime_on,
                              "actions": actions, "value_after": round(value(ledger, px), 2)})
    LEDGER.write_text(json.dumps(ledger, indent=1))

    print(f"Signal {sig_d.date()} · market filter {'ON (above' if regime_on else 'OFF (below'} 200-day avg by {100 * regime_gap:+.1f}%) · prices as of {asof.date()}")
    print("Top 12-1 momentum:", ", ".join(f"{s} {100 * ranks[s]:+.0f}%" for s in ranks.index[:15]))
    for act in actions:
        print(" ", act)
    print(f"Paper value ₹{value(ledger, px):,.0f}, cash ₹{ledger['cash']:,.0f}. Ledger: {LEDGER}")


if __name__ == "__main__":
    main()
