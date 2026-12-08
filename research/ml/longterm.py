"""
Long-term (monthly-rebalanced, delivery/CNC) strategy study on daily NSE data.

Pre-registered (decided before looking at results, see docs/experiments):
  strategies  mom12_1, mom6_1, volmom, lowvol, high52, mom12_1_regime — top K=10, equal weight
  rebalance   signal at month-end close, orders at the NEXT session's open
  trading     sell names that dropped out of the top K, buy the new ones with equal slices;
              names that stay are not re-weighted (keeps turnover and charges down)
  costs       CNC charges per order (STT 0.1% both sides, NSE txn, SEBI, stamp 0.015% buy, GST),
              DP ₹15.34 per sell, 5 bp slippage per side, whole shares only
  tax         approximate: FY-end STCG 20%, LTCG 12.5% above ₹1.25L (current rates applied to all
              years; short-term losses offset gains). An estimate, not tax advice.
  selection   best after-tax Sharpe in 2011–2018; 2019–2026 is the out-of-sample test
Survivorship bias: the universe is today's large caps (see universe.py); the equal-weight
universe benchmark shares that bias, so compare against it.

Usage:  python longterm.py [--capital 500000]
"""
import argparse
import json
import math
import pathlib
from collections import defaultdict

import numpy as np
import pandas as pd

DATA = pathlib.Path(__file__).parent / "data"
K = 10
SLIP = 0.0005
DP = 15.34
STRATS = ["mom12_1", "mom6_1", "volmom", "lowvol", "high52", "mom12_1_regime"]
IS_END = pd.Timestamp("2018-12-31")


def cnc_charges(side: str, notional: float) -> float:
    stt = 0.001 * notional
    txn = 0.0000307 * notional
    sebi = 1e-6 * notional
    stamp = 0.00015 * notional if side == "BUY" else 0.0
    gst = 0.18 * (txn + sebi)
    return stt + txn + sebi + stamp + gst + (DP if side == "SELL" else 0.0)


def load(listed_before=None):
    p = pd.read_parquet(DATA / "daily.parquet")
    p["date"] = pd.to_datetime(p["date"])
    if listed_before:
        first = p.groupby("symbol")["date"].min()
        keep = first[first <= pd.Timestamp(listed_before)].index
        p = p[p["symbol"].isin(keep)]
    per_day = p.groupby("date")["symbol"].nunique()
    cal = per_day.index[per_day >= min(50, int(0.6 * p["symbol"].nunique()))]
    p = p[p["date"].isin(cal)]
    close = p.pivot(index="date", columns="symbol", values="close").reindex(cal)
    open_ = p.pivot(index="date", columns="symbol", values="open").reindex(cal)
    raw = p.pivot(index="date", columns="symbol", values="raw_close").reindex(cal)
    factor = (close / raw)
    return close, open_, factor


def scores(close: pd.DataFrame) -> dict:
    r = close.pct_change(fill_method=None)
    vol = r.rolling(252, min_periods=200).std() * math.sqrt(252)
    mom12 = close.shift(21) / close.shift(252) - 1
    mom6 = close.shift(21) / close.shift(126) - 1
    high = close / close.rolling(252, min_periods=200).max()
    ew = (1 + r.mean(axis=1).fillna(0)).cumprod()            # equal-weight universe index
    regime_on = ew > ew.rolling(200).mean()
    return {"mom12_1": mom12, "mom6_1": mom6, "volmom": mom12 / vol, "lowvol": -vol, "high52": high,
            "mom12_1_regime": mom12, "_regime": regime_on, "_ew": ew}


def simulate(name, close, open_, sc, capital, tax=True):
    dates = close.index
    month_end = dates[pd.Series(dates.month, index=dates).ne(pd.Series(dates.month, index=dates).shift(-1)).values]
    rebal_exec = {}                                            # exec date -> signal date
    for d in month_end:
        i = dates.get_loc(d)
        if i + 1 < len(dates) and d >= dates[260]:
            rebal_exec[dates[i + 1]] = d
    cash = float(capital)
    shares = defaultdict(int)
    lots = defaultdict(list)                                    # symbol -> [(date, qty, cost/share)]
    realized = []                                               # (sell date, gain, holding days)
    charges_total = 0.0
    taxes_paid = 0.0
    equity = []
    trades = 0
    last_fy = None
    for d in dates:
        fy = d.year if d.month > 3 else d.year - 1
        if last_fy is not None and fy != last_fy:
            taxes_paid_now = _fy_tax(realized, last_fy) if tax else 0.0
            cash -= taxes_paid_now
            taxes_paid += taxes_paid_now
        last_fy = fy
        if d in rebal_exec:
            sig_d = rebal_exec[d]
            s = sc[name].loc[sig_d].dropna()
            elig = close.loc[:sig_d].iloc[-260:].notna().all()
            s = s[elig.reindex(s.index).fillna(False)]
            if name.endswith("_regime") and not bool(sc["_regime"].loc[sig_d]):
                target = set()
            else:
                target = set(s.sort_values(ascending=False).index[:K])
            px = open_.loc[d]
            # sells
            for sym in [x for x in list(shares) if shares[x] > 0 and x not in target]:
                p = px.get(sym)
                if p is None or np.isnan(p):
                    continue                                    # no price today: keep, retry next month
                fill = p * (1 - SLIP)
                qty = shares[sym]
                ch = cnc_charges("SELL", fill * qty)
                cash += fill * qty - ch
                charges_total += ch
                trades += 1
                for (bd, q, c) in lots.pop(sym, []):
                    realized.append((d, (fill - c) * q - ch * q / qty, (d - bd).days))
                shares[sym] = 0
            # buys: equal slices of current equity for each new name, limited by cash
            held = {x for x in shares if shares[x] > 0}
            new = [x for x in target if x not in held and not np.isnan(px.get(x, np.nan))]
            if new:
                eq = cash + sum(shares[x] * (close.loc[sig_d, x] if not np.isnan(close.loc[sig_d, x]) else 0) for x in held)
                slice_ = min(eq / K, cash / len(new))
                for sym in new:
                    fill = px[sym] * (1 + SLIP)
                    qty = int(slice_ / (fill * (1 + 0.00125)))
                    if qty <= 0:
                        continue
                    ch = cnc_charges("BUY", fill * qty)
                    if fill * qty + ch > cash:
                        continue
                    cash -= fill * qty + ch
                    charges_total += ch
                    trades += 1
                    shares[sym] += qty
                    lots[sym].append((d, qty, fill + ch / qty))
        cp = close.loc[d]
        value = cash + sum(q * (cp[s_] if not np.isnan(cp[s_]) else 0) for s_, q in shares.items() if q)
        equity.append((d, value))
    eq = pd.Series(dict(equity))
    return eq, {"charges": charges_total, "taxes": taxes_paid, "orders": trades}


def _fy_tax(realized, fy):
    start, end = pd.Timestamp(f"{fy}-04-01"), pd.Timestamp(f"{fy + 1}-03-31")
    st = sum(g for (d, g, h) in realized if start <= d <= end and h < 365)
    lt = sum(g for (d, g, h) in realized if start <= d <= end and h >= 365)
    if st < 0:                        # short-term loss can offset long-term gain
        lt += st
        st = 0
    return 0.20 * max(0.0, st) + 0.125 * max(0.0, lt - 125_000)


def perf(eq: pd.Series, start=None, end=None) -> dict:
    e = eq.loc[start:end]
    if len(e) < 30:
        return {}
    r = e.pct_change().dropna()
    yrs = len(r) / 248
    dd = (e / e.cummax() - 1).min()
    return {"cagr_pct": round(((e.iloc[-1] / e.iloc[0]) ** (1 / yrs) - 1) * 100, 2),
            "vol_pct": round(r.std() * math.sqrt(248) * 100, 2),
            "sharpe": round(r.mean() / r.std() * math.sqrt(248), 3),
            "max_dd_pct": round(dd * 100, 2),
            "years": round(yrs, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--capital", type=float, default=500_000)
    ap.add_argument("--listed-before", help="only stocks with data on/before this date (reduces IPO-winner bias)")
    ap.add_argument("--no-tax", action="store_true", help="skip the approximate capital-gains tax")
    a = ap.parse_args()
    close, open_, _ = load(a.listed_before)
    print("universe:", close.shape[1], "stocks")
    sc = scores(close)
    out = {"capital": a.capital, "k": K, "slippage_bps_per_side": SLIP * 1e4, "strategies": {}}
    start = close.index[261]
    for name in STRATS:
        eq, info = simulate(name, close, open_, sc, a.capital, tax=not a.no_tax)
        out["strategies"][name] = {
            "full": perf(eq, start), "in_sample_2011_2018": perf(eq, start, IS_END),
            "out_of_sample_2019_2026": perf(eq, IS_END + pd.Timedelta(days=1)),
            "charges": round(info["charges"]), "approx_tax": round(info["taxes"]), "orders": info["orders"],
            "final_value": round(float(eq.iloc[-1])),
        }
        print(f"{name:16s} full {out['strategies'][name]['full']}  IS {out['strategies'][name]['in_sample_2011_2018'].get('sharpe')}  "
              f"OOS {out['strategies'][name]['out_of_sample_2019_2026']}  charges ₹{info['charges']:,.0f} tax ₹{info['taxes']:,.0f}", flush=True)
        tag = (f"_{a.listed_before}" if a.listed_before else "") + ("_notax" if a.no_tax else "")
        eq.to_frame("equity").to_csv(DATA / f"lt_equity_{name}_{int(a.capital)}{tag}.csv")
    ew = sc["_ew"].loc[start:] * a.capital / sc["_ew"].loc[start]
    out["benchmark_equal_weight_no_costs"] = {"full": perf(ew), "in_sample_2011_2018": perf(ew, None, IS_END),
                                              "out_of_sample_2019_2026": perf(ew, IS_END + pd.Timedelta(days=1))}
    try:
        n = pd.read_parquet(DATA / "nifty50.parquet")
        n = n.set_index(pd.to_datetime(n["date"]))["close"].dropna()
        out["benchmark_nifty50_price_index"] = {"from": str(n.index[0].date()), "full": perf(n),
                                                "out_of_sample_2019_2026": perf(n, IS_END + pd.Timedelta(days=1))}
    except Exception as e:
        out["benchmark_nifty50_price_index"] = {"error": str(e)}
    is_best = max(STRATS, key=lambda s: out["strategies"][s]["in_sample_2011_2018"].get("sharpe", -9))
    out["selected_by_in_sample_sharpe"] = is_best
    print("\nbenchmark EW (no costs):", out["benchmark_equal_weight_no_costs"])
    print("benchmark NIFTY 50:", out["benchmark_nifty50_price_index"])
    print("selected (in-sample):", is_best, "→ out-of-sample", out["strategies"][is_best]["out_of_sample_2019_2026"])
    tag = (f"_{a.listed_before}" if a.listed_before else "") + ("_notax" if a.no_tax else "")
    (DATA / f"longterm_{int(a.capital)}{tag}.json").write_text(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    main()
