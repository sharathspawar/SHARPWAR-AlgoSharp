"""
Monthly report for "Momentum 12-1 + market filter + results check": what to trade by hand, why,
warning signs from NSE announcements, and progress against a Nifty 50 index fund.

It never places orders. You place them in Kite yourself (delivery/CNC, limit orders), then run
rebalance.py to record the same month in the paper ledger.

Run after the last trading day of the month:
  python fetch.py && python news_watch.py && python monthly_report.py
Writes data/reports/<date>.md and prints it.
"""
import argparse
import copy
import json
import pathlib
from datetime import datetime, timedelta

import pandas as pd
import requests

from longterm import K, SLIP, cnc_charges, load
from news_watch import load_news
from rebalance import LEDGER, latest_signal, pick_with_results_check, value

HERE = pathlib.Path(__file__).parent
REPORTS = HERE / "data" / "reports"
NIFTY_FUND = "118741"     # Nippon India Index Fund – Nifty 50, direct growth (NAVs via api.mfapi.in / AMFI)


def nifty_fund_return(since: str):
    try:
        d = requests.get(f"https://api.mfapi.in/mf/{NIFTY_FUND}", timeout=30).json()["data"]
        s = pd.Series({pd.to_datetime(x["date"], format="%d-%m-%Y"): float(x["nav"]) for x in d}).sort_index()
        start = s[s.index >= pd.Timestamp(since)]
        return (s.iloc[-1] / start.iloc[0] - 1) if len(start) else None, str(s.index[-1].date())
    except Exception:
        return None, None


def plan_orders(ledger: dict, target: list, px: pd.Series, capital: float) -> list:
    """Orders to move from the ledger's holdings to the target, sized like rebalance.py (no mutation)."""
    led = copy.deepcopy(ledger) if ledger else {"cash": capital, "holdings": {}}
    orders = []
    for sym in [s for s in led["holdings"] if s not in target]:
        h = led["holdings"].pop(sym)
        p = float(px[sym])
        led["cash"] += p * (1 - SLIP) * h["qty"] - cnc_charges("SELL", p * h["qty"])
        orders.append({"side": "SELL", "symbol": sym, "qty": h["qty"], "last": p, "limit": round(p * 0.995, 1)})
    new = [s for s in target if s not in led["holdings"] and s in px]
    if new:
        eq = value(led, px)
        slice_ = min(eq / K, led["cash"] / len(new))
        for sym in new:
            p = float(px[sym])
            qty = int(slice_ / (p * (1 + SLIP) * 1.00125))
            if qty <= 0:
                orders.append({"side": "SKIP", "symbol": sym, "qty": 0, "last": p,
                               "why": f"one share ₹{p:,.0f} is more than a ₹{slice_:,.0f} slot"})
                continue
            orders.append({"side": "BUY", "symbol": sym, "qty": qty, "last": p, "limit": round(p * 1.005, 1)})
    return orders


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--capital", type=float, default=100_000, help="only used when there is no ledger yet")
    ap.add_argument("--no-results-check", action="store_true")
    a = ap.parse_args()

    close, _, factor = load()
    px = (close / factor).iloc[-1].dropna()
    asof = close.index[-1]
    sig_d, _, regime_on, ranks, regime_gap = latest_signal(close)
    target, notes = ([], [])
    if regime_on:
        target, notes = pick_with_results_check(ranks, K, check=not a.no_results_check)
    ledger = json.loads(LEDGER.read_text()) if LEDGER.exists() else None
    already = ledger and ledger.get("last_signal") == str(sig_d.date())
    orders = [] if already else plan_orders(ledger, target, px, a.capital)

    L = [f"# Monthly report: {asof:%d %b %Y}",
         "",
         f"**Strategy:** Momentum 12-1 + market filter + results check. Signal: {sig_d:%d %b %Y} close. Prices: {asof:%d %b %Y} close.",
         "**This is research, not investment advice.** Orders are placed by you, by hand.",
         "",
         "## 1. Market filter",
         f"Equal-weight index of the universe is **{100 * regime_gap:+.1f}%** vs its 200-day average → "
         + ("**ON: invest in the picks.**" if regime_on else "**OFF: hold cash, sell everything.**"),
         "",
         "## 2. Orders to place in Kite (CNC / delivery, LIMIT)"]
    if already:
        L.append(f"Already done for the {sig_d:%d %b} signal (ledger updated {ledger['history'][-1]['date']}). Nothing to do until the next month-end.")
    elif not orders:
        L.append("No changes this month.")
    else:
        L += ["| Action | Stock | Qty | Last close | Limit price | Note |", "|---|---|---|---|---|---|"]
        for o in orders:
            if o["side"] == "SKIP":
                L.append(f"| skip | {o['symbol']} | — | ₹{o['last']:,.1f} | — | {o['why']} |")
            else:
                L.append(f"| **{o['side']}** | {o['symbol']} | {o['qty']} | ₹{o['last']:,.1f} | ₹{o['limit']:,.1f} | "
                         f"{'sell: dropped out of top 10' if o['side'] == 'SELL' else 'buy: new in top 10'} |")
        L += ["", "Limit prices are 0.5% through the last close so they fill near the open. If one doesn't fill, "
              "re-check the price before raising it. After placing, run `python rebalance.py` to record the month."]

    L += ["", "## 3. Why these stocks (momentum ranking, results check)",
          "| Rank | Stock | 12-1 momentum | Latest quarter | Net profit | Year ago | Check |", "|---|---|---|---|---|---|---|"]
    for i, n in enumerate(notes, 1):
        L.append(f"| {i} | {n['symbol']} | {n['momentum_pct']:+.1f}% | {n.get('quarter', '—')} | "
                 f"{'₹' + str(n['net_profit_cr']) + ' cr' if 'net_profit_cr' in n else '—'} | "
                 f"{'₹' + str(n['year_ago_cr']) + ' cr' if 'year_ago_cr' in n else '—'} | "
                 f"{'**SKIP**: ' if n['decision'] == 'SKIP' else ''}{n['status']} |")
    if notes:
        unchecked = [n["symbol"] for n in notes if n["status"] != "profit up" and n["decision"] == "PICK"]
        if unchecked:
            L.append(f"\nResults not verifiable from free data for: {', '.join(unchecked)}. Check their latest results on NSE before buying.")

    watched = set(target) | set((ledger or {}).get("holdings", {}))
    news = [r for r in load_news(35) if r["symbol"] in watched and r["flag"] != "INFO"]
    L += ["", "## 4. Warning signs (NSE announcements, last 35 days)"]
    if not news:
        L.append("No red/amber/positive flags stored for these stocks. (The watcher only knows what it saw: run `news_watch.py` daily.)")
    else:
        L += ["| Flag | Time | Stock | Announcement |", "|---|---|---|---|"]
        order = {"RED": 0, "AMBER": 1, "GOOD": 2}
        for r in sorted(news, key=lambda r: (order.get(r["flag"], 3), r["symbol"])):
            L.append(f"| {r['flag']} | {r['time']} | {r['symbol']} | [{r['text'][:120].replace('|', '/')}]({r['link']}) |")
        if any(r["flag"] == "RED" for r in news):
            L.append("\n**RED flags: read the announcement before buying or keeping that stock.**")

    L += ["", "## 5. Progress (paper ledger) vs a Nifty 50 index fund"]
    if ledger:
        v = value(ledger, px)
        ret = v / ledger["start_capital"] - 1
        fund_ret, fund_date = nifty_fund_return(ledger["started"])
        L.append(f"Started {ledger['started']} with ₹{ledger['start_capital']:,.0f}. Now ₹{v:,.0f} (**{100 * ret:+.2f}%**), cash ₹{ledger['cash']:,.0f}.")
        if fund_ret is not None:
            L.append(f"Nifty 50 index fund over the same period (NAV to {fund_date}): **{100 * fund_ret:+.2f}%**.")
        else:
            L.append("Nifty 50 index fund comparison: no fund NAV published since the start date yet.")
        L += ["", "| Holding | Qty | Cost | Last | Change |", "|---|---|---|---|---|"]
        for sym, h in ledger["holdings"].items():
            p = float(px.get(sym, h["cost"]))
            L.append(f"| {sym} | {h['qty']} | ₹{h['cost']:,.2f} | ₹{p:,.2f} | {100 * (p / h['cost'] - 1):+.1f}% |")
    else:
        L.append("No ledger yet: `python rebalance.py --capital <amount>` starts one.")

    REPORTS.mkdir(parents=True, exist_ok=True)
    path = REPORTS / f"{asof:%Y-%m-%d}.md"
    path.write_text("\n".join(L) + "\n")
    print("\n".join(L))
    print(f"\n(saved to {path})")


if __name__ == "__main__":
    main()
