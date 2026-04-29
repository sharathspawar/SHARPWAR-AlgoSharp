import pandas as pd
import numpy as np


def ema(df, period, col="close"):
    return df[col].ewm(span=period, adjust=False).mean()


def rsi(df, period=14, col="close"):
    delta = df[col].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(span=period, adjust=False).mean()
    avg_loss = loss.ewm(span=period, adjust=False).mean()
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))


def macd(df, fast=12, slow=26, signal=9, col="close"):
    ema_fast = ema(df, fast, col)
    ema_slow = ema(df, slow, col)
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram


def atr(df, period=14):
    high_low = df["high"] - df["low"]
    high_close = (df["high"] - df["close"].shift()).abs()
    low_close = (df["low"] - df["close"].shift()).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    return tr.ewm(span=period, adjust=False).mean()


def vwap(df):
    typical_price = (df["high"] + df["low"] + df["close"]) / 3
    return (typical_price * df["volume"]).cumsum() / df["volume"].cumsum()


def bollinger_bands(df, period=20, std=2, col="close"):
    sma = df[col].rolling(window=period).mean()
    std_dev = df[col].rolling(window=period).std()
    upper = sma + (std * std_dev)
    lower = sma - (std * std_dev)
    return upper, sma, lower


def compute_beta(df_stock, df_nifty, period=60):
    """
    Compute live beta of stock vs NIFTY50 over last N trading days.
    Beta > 1 = moves more than market. Beta < 1 = defensive.
    Returns 1.0 if insufficient data.
    """
    stock_ret = df_stock["close"].pct_change().dropna()
    nifty_ret = df_nifty["close"].pct_change().dropna()
    combined  = pd.concat([stock_ret, nifty_ret], axis=1, join="inner")
    combined.columns = ["stock", "nifty"]
    combined  = combined.tail(period)
    if len(combined) < 10:
        return 1.0
    var = combined["nifty"].var()
    if var == 0:
        return 1.0
    return round(combined["stock"].cov(combined["nifty"]) / var, 2)


def add_all_indicators(df):
    """Add all indicators to a dataframe."""
    df = df.copy()
    df["ema9"]   = ema(df, 9)
    df["ema21"]  = ema(df, 21)
    df["ema50"]  = ema(df, 50)
    df["rsi"]    = rsi(df, 14)
    df["atr"]    = atr(df, 14)
    df["vwap"]   = vwap(df)
    df["macd"], df["macd_signal"], df["macd_hist"] = macd(df)
    df["bb_upper"], df["bb_mid"], df["bb_lower"]   = bollinger_bands(df)
    return df
