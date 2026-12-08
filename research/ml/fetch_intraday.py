"""
Yahoo 5-minute candles (Yahoo keeps only the last ~60 days) + 1 year of daily candles, for a
short real-data backtest of AlgoSharp's own universe. Personal research use; written to
data/intraday/ (git-ignored). Times are converted to naive IST.

Usage:  python fetch_intraday.py SYMBOL [SYMBOL ...]
"""
import pathlib
import sys

import pandas as pd
import yfinance as yf

OUT = pathlib.Path(__file__).parent / "data" / "intraday"


def get(ticker, **kw):
    df = yf.download(ticker, auto_adjust=False, progress=False, threads=False, **kw)
    if df is None or df.empty:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]].dropna()
    idx = pd.to_datetime(df.index)
    if idx.tz is not None:
        idx = idx.tz_convert("Asia/Kolkata").tz_localize(None)
    df.index = idx
    return df


def main(symbols):
    OUT.mkdir(parents=True, exist_ok=True)
    nifty = get("^NSEI", period="1y", interval="1d")
    nifty.to_csv(OUT / "NIFTY50_1d.csv")
    for s in symbols:
        m5 = get(f"{s}.NS", period="60d", interval="5m")
        d1 = get(f"{s}.NS", period="1y", interval="1d")
        if m5.empty or d1.empty:
            print(f"{s}: no data")
            continue
        m5 = m5[(m5.index.time >= pd.Timestamp("09:15").time()) & (m5.index.time < pd.Timestamp("15:30").time())]
        m5.to_csv(OUT / f"{s}_5m.csv")
        d1.to_csv(OUT / f"{s}_1d.csv")
        print(f"{s}: {len(m5)} 5m bars ({m5.index[0]} → {m5.index[-1]}), {len(d1)} daily")


if __name__ == "__main__":
    main(sys.argv[1:])
