import numpy as np


def detect_trend(df, periods=10):
    """
    Detect trend using higher highs/lows (bullish) or lower highs/lows (bearish).
    Returns: 'bullish', 'bearish', 'sideways'
    """
    highs = df["high"].iloc[-periods:].values
    lows = df["low"].iloc[-periods:].values

    hh = all(highs[i] >= highs[i-1] for i in range(1, len(highs)))
    hl = all(lows[i] >= lows[i-1] for i in range(1, len(lows)))
    lh = all(highs[i] <= highs[i-1] for i in range(1, len(highs)))
    ll = all(lows[i] <= lows[i-1] for i in range(1, len(lows)))

    if hh and hl:
        return "bullish"
    elif lh and ll:
        return "bearish"
    return "sideways"


def detect_flag(df, trend_periods=10, flag_periods=5):
    """
    Detect bull/bear flag: strong move followed by tight consolidation.
    Returns: 'bull_flag', 'bear_flag', None
    """
    if len(df) < trend_periods + flag_periods:
        return None

    # Trend portion
    trend_df = df.iloc[-(trend_periods + flag_periods):-flag_periods]
    trend_move = (trend_df["close"].iloc[-1] - trend_df["close"].iloc[0]) / trend_df["close"].iloc[0]

    # Flag portion (consolidation)
    flag_df = df.iloc[-flag_periods:]
    flag_range = (flag_df["high"].max() - flag_df["low"].min()) / flag_df["close"].mean()

    if trend_move > 0.02 and flag_range < 0.01:
        return "bull_flag"
    elif trend_move < -0.02 and flag_range < 0.01:
        return "bear_flag"
    return None


def detect_double_top(df, tolerance=0.005, lookback=20):
    """Detect double top pattern (bearish reversal)."""
    highs = df["high"].iloc[-lookback:].values
    peak1_idx = np.argmax(highs[:len(highs)//2])
    peak2_idx = np.argmax(highs[len(highs)//2:]) + len(highs)//2

    peak1 = highs[peak1_idx]
    peak2 = highs[peak2_idx]

    if abs(peak1 - peak2) / peak1 <= tolerance:
        neckline = df["low"].iloc[-lookback:].min()
        return {"pattern": "double_top", "level": round(peak1, 2), "neckline": round(neckline, 2)}
    return None


def detect_double_bottom(df, tolerance=0.005, lookback=20):
    """Detect double bottom pattern (bullish reversal)."""
    lows = df["low"].iloc[-lookback:].values
    bottom1_idx = np.argmin(lows[:len(lows)//2])
    bottom2_idx = np.argmin(lows[len(lows)//2:]) + len(lows)//2

    bottom1 = lows[bottom1_idx]
    bottom2 = lows[bottom2_idx]

    if abs(bottom1 - bottom2) / bottom1 <= tolerance:
        neckline = df["high"].iloc[-lookback:].max()
        return {"pattern": "double_bottom", "level": round(bottom1, 2), "neckline": round(neckline, 2)}
    return None


def get_all_patterns(df_daily, df_intraday):
    """Run all pattern detections and return summary."""
    results = {}
    results["daily_trend"]     = detect_trend(df_daily, periods=10)
    results["intraday_trend"]  = detect_trend(df_intraday, periods=10)
    results["flag"]            = detect_flag(df_intraday)
    results["double_top"]      = detect_double_top(df_daily)
    results["double_bottom"]   = detect_double_bottom(df_daily)
    return results
