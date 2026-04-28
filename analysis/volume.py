import numpy as np


def is_volume_confirmed(df, lookback=20, multiplier=1.5):
    """Check if latest candle has above-average volume (confirms move)."""
    if len(df) < lookback:
        return False
    avg_volume = df["volume"].iloc[-lookback:-1].mean()
    current_volume = df["volume"].iloc[-1]
    return current_volume >= avg_volume * multiplier


def volume_trend(df, periods=5):
    """
    Returns: 'increasing', 'decreasing', 'neutral'
    Checks if volume is rising or falling over last N candles.
    """
    recent = df["volume"].iloc[-periods:]
    slope = np.polyfit(range(len(recent)), recent, 1)[0]
    avg = recent.mean()
    if slope > avg * 0.05:
        return "increasing"
    elif slope < -avg * 0.05:
        return "decreasing"
    return "neutral"


def buy_sell_pressure(quote):
    """
    Analyse live buy/sell depth from Kite quote.
    Returns: ratio > 1 = buy pressure, < 1 = sell pressure
    """
    buy_qty = quote.get("buy_quantity", 0)
    sell_qty = quote.get("sell_quantity", 1)
    if sell_qty == 0:
        return float("inf")
    return round(buy_qty / sell_qty, 2)


def is_breakout_real(df, level, direction="up", lookback=20, vol_multiplier=1.5):
    """
    Check if a price breakout is backed by volume.
    direction: 'up' for bullish breakout, 'down' for bearish breakdown.
    """
    last_close = df["close"].iloc[-1]
    volume_ok = is_volume_confirmed(df, lookback, vol_multiplier)

    if direction == "up":
        price_ok = last_close > level
    else:
        price_ok = last_close < level

    return price_ok and volume_ok
