"""
Measure what each AlgoSharpCore score ingredient predicts.

For every 5-minute bar in the entry window (09:30–13:30) of every symbol, this calls the
strategy's own _generate_signal with exactly the inputs the strategy would have had (daily
history before that day, the last 75 intraday candles, no depth) and records each ingredient's
points for the BUY and SHORT side, plus forward returns measured from the NEXT bar's open:
  r30  → close 6 bars later (30 min),  r60 → close 12 bars later,  reod → close of the 15:05 bar.
Forward returns never leave the session.

Usage (from apex_terminal/):
  python scripts/score_components.py ../research/ml/data/intraday --out /tmp/components.parquet
"""
import argparse
import pathlib
import sys
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

ENTRY_START, ENTRY_END, LAST_BAR = "09:30", "13:30", "15:05"


def read(path):
    df = pd.read_csv(path, index_col=0, parse_dates=True)
    return df[["open", "high", "low", "close", "volume"]].astype(float).sort_index()


def run_symbol(args):
    data_dir, sym = args
    import logging
    import structlog
    structlog.configure(wrapper_class=structlog.make_filtering_bound_logger(logging.WARNING))
    from app.services.strategy.algosharp_core import _generate_signal
    d = pathlib.Path(data_dir)
    bars = read(d / f"{sym}_5m.csv")
    daily = read(d / f"{sym}_1d.csv")
    nifty = read(d / "NIFTY50_1d.csv")
    rows = []
    days = bars.index.normalize()
    prev_close = bars["close"].groupby(days).last().shift(1)
    for day, g in bars.groupby(days):
        if pd.isna(prev_close.get(day)):
            continue
        dd = daily[daily.index < day].tail(90)
        nn = nifty[nifty.index < day].tail(90)
        if len(dd) < 30:
            continue
        idx = list(g.index)
        last = g.between_time(LAST_BAR, LAST_BAR)
        eod_close = float(last["close"].iloc[0]) if len(last) else None
        quote = {"ohlc": {"open": float(g["open"].iloc[0]), "close": float(prev_close[day])},
                 "buy_quantity": 0, "sell_quantity": 0}
        for i, ts in enumerate(idx[:-1]):
            hm = ts.strftime("%H:%M")
            # the strategy decides at the bar's CLOSE, so the decision time is ts + 5 min
            close_hm = (ts + pd.Timedelta(minutes=5)).strftime("%H:%M")
            if not (ENTRY_START <= close_hm < ENTRY_END):
                continue
            hist = bars[bars.index <= ts].tail(75)
            if len(hist) < 20:
                continue
            sig = _generate_signal(symbol=sym, df_daily=dd.copy(), df_intraday=hist.copy(), quote=quote,
                                   df_nifty=nn.copy(), vix_level=18.0, usdinr=96.0)
            comp = sig.get("components")
            if comp is None:
                continue
            entry = float(g.loc[idx[i + 1], "open"])
            def fwd(k):
                j = i + k
                return float(g.loc[idx[j], "close"]) / entry - 1 if j < len(idx) and idx[j].strftime("%H:%M") <= LAST_BAR else None
            row = {"symbol": sym, "time": ts, "day": day, "hm": close_hm,
                   "buy_score": comp["buy_score"], "short_score": comp["short_score"],
                   "r30": fwd(6), "r60": fwd(12), "reod": (eod_close / entry - 1) if eod_close else None,
                   "atr_pct": None}
            for k, v in comp["buy"].items():
                row[f"b_{k}"] = v
            for k, v in comp["short"].items():
                row[f"s_{k}"] = v
            rows.append(row)
    return sym, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir")
    ap.add_argument("--out", required=True)
    ap.add_argument("--workers", type=int, default=16)
    a = ap.parse_args()
    syms = sorted(p.name.split("_")[0] for p in pathlib.Path(a.data_dir).glob("*_5m.csv"))
    all_rows = []
    with ProcessPoolExecutor(a.workers) as ex:
        for sym, rows in ex.map(run_symbol, [(a.data_dir, s) for s in syms]):
            print(f"{sym}: {len(rows)} bars", flush=True)
            all_rows += rows
    df = pd.DataFrame(all_rows)
    comp_cols = [c for c in df.columns if c.startswith(("b_", "s_"))]
    df[comp_cols] = df[comp_cols].fillna(0)
    df.to_pickle(a.out)
    print(f"saved {len(df)} rows × {len(comp_cols)} ingredients → {a.out}")


if __name__ == "__main__":
    main()
