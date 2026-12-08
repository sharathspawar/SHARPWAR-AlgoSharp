import numpy as np


def is_volume_confirmed(df, lookback=20, multiplier=1.5):
    """Check if latest candle has above-average volume (confirms the move)."""
    if len(df) < lookback:
        return False
    avg_volume     = df["volume"].iloc[-lookback:-1].mean()
    current_volume = df["volume"].iloc[-1]
    return current_volume >= avg_volume * multiplier


def volume_trend(df, periods=5):
    """
    Returns: 'increasing', 'decreasing', 'neutral'
    """
    recent = df["volume"].iloc[-periods:]
    slope  = np.polyfit(range(len(recent)), recent, 1)[0]
    avg    = recent.mean()
    if slope > avg * 0.05:
        return "increasing"
    elif slope < -avg * 0.05:
        return "decreasing"
    return "neutral"


def buy_sell_pressure(quote: dict) -> float:
    """
    Live buy/sell depth ratio from a Kite quote dict.
    Returns: ratio > 1 = buy pressure, < 1 = sell pressure.
    Returns 1.0 (neutral) when depth is unknown: either side missing or zero. The Angel feed
    runs in LTP mode, which carries no depth, and this used to return inf there. That gave
    every BUY setup a free "+5 buy pressure" and blocked the matching sell-pressure points.
    """
    buy_qty  = quote.get("buy_quantity") or 0
    sell_qty = quote.get("sell_quantity") or 0
    if buy_qty <= 0 or sell_qty <= 0:
        return 1.0
    return round(buy_qty / sell_qty, 2)


def is_breakout_real(df, level, direction="up", lookback=20, vol_multiplier=1.5):
    """Check if a price breakout is backed by volume."""
    last_close = df["close"].iloc[-1]
    volume_ok  = is_volume_confirmed(df, lookback, vol_multiplier)

    if direction == "up":
        price_ok = last_close > level
    else:
        price_ok = last_close < level

    return price_ok and volume_ok
