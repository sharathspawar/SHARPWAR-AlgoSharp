"""
Download daily candles from Yahoo Finance for personal, non-commercial research.

Yahoo's data may not be redistributed: it is written to research/ml/data/ (git-ignored) and
never committed. Swap this module for Angel One SmartAPI candles once that account is live.

Prices are split/bonus/dividend-adjusted the way Qlib does it: factor = AdjClose / Close,
OHLC × factor, volume ÷ factor, so ratios across days are continuous. Same-day ratios
(close/open) are unaffected by the adjustment.

Usage:  python fetch.py [--start 2010-01-01]
"""
import argparse
import pathlib
import sys
import time

import pandas as pd
import yfinance as yf

from universe import BENCHMARK, STOCKS, yahoo_ticker

DATA = pathlib.Path(__file__).parent / "data"


def download(ticker: str, start: str) -> pd.DataFrame:
    for attempt in range(3):
        try:
            df = yf.download(ticker, start=start, auto_adjust=False, progress=False, threads=False)
            break
        except Exception as e:  # network hiccup
            if attempt == 2:
                raise
            print(f"  retry {ticker}: {e}", file=sys.stderr)
            time.sleep(2 * (attempt + 1))
    if df is None or df.empty:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.rename(columns=str.lower).rename(columns={"adj close": "adj_close"})
    df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
    df = df[["open", "high", "low", "close", "adj_close", "volume"]].dropna(subset=["close"])
    factor = (df["adj_close"] / df["close"]).where(df["close"] > 0)
    out = pd.DataFrame({
        "open": df["open"] * factor,
        "high": df["high"] * factor,
        "low": df["low"] * factor,
        "close": df["adj_close"],
        "volume": df["volume"] / factor,
        "raw_close": df["close"],
        "factor": factor,
    })
    # Yahoo sometimes returns zero-volume placeholder rows on holidays; treat as missing.
    out.loc[out["volume"] <= 0, ["open", "high", "low", "close", "volume"]] = float("nan")
    return out.dropna(subset=["close"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2010-01-01")
    args = ap.parse_args()
    DATA.mkdir(exist_ok=True)

    frames, failed = [], []
    for i, sym in enumerate(STOCKS, 1):
        df = download(yahoo_ticker(sym), args.start)
        if df.empty or len(df) < 300:
            failed.append(sym)
            print(f"[{i}/{len(STOCKS)}] {sym}: no/too little data ({len(df)} rows)")
            continue
        df["symbol"] = sym
        frames.append(df)
        print(f"[{i}/{len(STOCKS)}] {sym}: {len(df)} rows {df.index[0].date()} → {df.index[-1].date()}")

    panel = pd.concat(frames).reset_index().rename(columns={"index": "date", "Date": "date"})
    panel.to_parquet(DATA / "daily.parquet", index=False)

    bench = download(BENCHMARK, args.start)
    bench.reset_index().rename(columns={"index": "date", "Date": "date"}).to_parquet(DATA / "nifty50.parquet", index=False)
    print(f"\nSaved {panel['symbol'].nunique()} stocks, {len(panel)} rows; NIFTY 50 {len(bench)} rows.")
    if failed:
        print("Skipped:", ", ".join(failed))


if __name__ == "__main__":
    main()
