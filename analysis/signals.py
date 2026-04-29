from indicators import add_all_indicators, compute_beta
from analysis.supply_demand import find_zones, get_nearest_zone
from analysis.volume import is_volume_confirmed, buy_sell_pressure
from analysis.patterns import get_all_patterns, detect_trend
import config


def generate_signal(symbol, df_daily, df_intraday, quote, df_nifty=None):
    """
    3-layer signal engine:
      Layer 1: Supply & Demand
      Layer 2: Chart Patterns + Indicators
      Layer 3: Volume confirmation

    Returns dict with:
      signal   : 'BUY', 'SELL', 'SHORT', 'NONE'
      entry    : float
      target   : float
      stop_loss: float
      reason   : str
      confidence: int (0-100)
    """
    result = {
        "symbol": symbol,
        "signal": "NONE",
        "entry": None,
        "target": None,
        "stop_loss": None,
        "reason": "",
        "confidence": 0,
        "live_beta": 1.0
    }

    if df_daily.empty or df_intraday.empty:
        result["reason"] = "No data"
        return result

    current_price = df_intraday["close"].iloc[-1]

    # Lesson: gap-up stocks dump in the first 30 min — detect and penalise
    prev_close  = quote.get("ohlc", {}).get("close", current_price)
    today_open  = quote.get("ohlc", {}).get("open", current_price)
    gap_up_pct  = (today_open - prev_close) / prev_close if prev_close else 0
    is_gap_up   = gap_up_pct > config.GAP_UP_THRESHOLD

    # Lesson: relative strength — stock up >1% when market is mixed = institutional buying
    pct_change_today = (current_price - prev_close) / prev_close if prev_close else 0

    # Add indicators
    df_daily    = add_all_indicators(df_daily)
    df_intraday = add_all_indicators(df_intraday)

    # Layer 1: Supply & Demand
    demand_zones, supply_zones = find_zones(df_daily)
    nearest_demand, nearest_supply = get_nearest_zone(current_price, demand_zones, supply_zones)

    # Layer 2: Patterns & Indicators
    patterns   = get_all_patterns(df_daily, df_intraday)
    rsi_val    = df_intraday["rsi"].iloc[-1]
    macd_hist  = df_intraday["macd_hist"].iloc[-1]
    ema9       = df_intraday["ema9"].iloc[-1]
    ema21      = df_intraday["ema21"].iloc[-1]
    vwap_val   = df_intraday["vwap"].iloc[-1]
    atr_val    = df_intraday["atr"].iloc[-1]

    # Layer 3: Volume
    vol_confirmed = is_volume_confirmed(df_intraday)
    bs_ratio      = buy_sell_pressure(quote)

    # Live ATR% — what percentage of price does this stock move per day right now
    live_atr_pct = (atr_val / current_price * 100) if current_price > 0 else 0

    # Live Beta — computed from 60 days of daily returns vs NIFTY50
    live_beta = compute_beta(df_daily, df_nifty) if df_nifty is not None and not df_nifty.empty else 1.0

    # Static tier and catalyst from metadata (qualitative — doesn't change often)
    tier     = config.STOCK_UNIVERSE.get(symbol, ("T2", ""))[0]
    catalyst = config.STOCK_UNIVERSE.get(symbol, ("T2", ""))[1]

    score = 0
    reasons = []

    # --- BUY signal scoring ---
    if patterns["intraday_trend"] == "bullish":
        score += 20
        reasons.append("intraday uptrend")

    if nearest_demand and abs(current_price - nearest_demand["high"]) / current_price < 0.01:
        score += 25
        reasons.append(f"near demand zone ₹{nearest_demand['low']}-{nearest_demand['high']}")

    if ema9 > ema21:
        score += 10
        reasons.append("EMA9 > EMA21")

    if current_price > vwap_val:
        score += 10
        reasons.append("above VWAP")

    if 40 < rsi_val < 65:
        score += 10
        reasons.append(f"RSI {round(rsi_val, 1)} healthy")

    if macd_hist > 0:
        score += 10
        reasons.append("MACD positive")

    if vol_confirmed:
        score += 10
        reasons.append("volume confirmed")

    if bs_ratio > 1.5:
        score += 5
        reasons.append(f"buy pressure {bs_ratio}x")

    if patterns.get("flag") == "bull_flag":
        score += 10
        reasons.append("bull flag pattern")

    # Lesson: relative strength — outperforming peers = smart money accumulating
    if pct_change_today > 0.01:
        score += 15
        reasons.append(f"relative strength +{round(pct_change_today*100, 1)}%")

    # Dual-list signal (NSE live data lesson): stock is BOTH a volume leader AND a gainer today
    if pct_change_today > 0.015 and vol_confirmed:
        score += 20
        reasons.append("dual-list: vol leader + gainer — highest conviction")

    # USDINR boost for IT stocks
    sector = config.SECTOR_MAP.get(symbol, "")
    if sector == "IT" and config.USDINR >= config.USDINR_IT_THRESHOLD:
        score += 10
        reasons.append(f"IT tailwind: USDINR={config.USDINR}")

    # VIX-based target multiplier — high VIX means bigger moves are realistic
    if config.VIX_LEVEL >= config.VIX_HIGH_THRESHOLD:
        score += 5
        reasons.append(f"VIX={config.VIX_LEVEL} elevated — wider moves expected")

    # Lesson: gap-up trap — if stock gapped up and momentum not confirmed, penalise BUY
    if is_gap_up and not vol_confirmed:
        score -= 30
        reasons.append(f"gap-up {round(gap_up_pct*100, 1)}% without volume — risky")

    # --- SHORT signal scoring (opposite) ---
    short_score = 0
    short_reasons = []

    if patterns["intraday_trend"] == "bearish":
        short_score += 20
        short_reasons.append("intraday downtrend")

    if nearest_supply and abs(nearest_supply["low"] - current_price) / current_price < 0.01:
        short_score += 25
        short_reasons.append(f"near supply zone ₹{nearest_supply['low']}-{nearest_supply['high']}")

    if ema9 < ema21:
        short_score += 10
        short_reasons.append("EMA9 < EMA21")

    if current_price < vwap_val:
        short_score += 10
        short_reasons.append("below VWAP")

    if rsi_val > 70:
        short_score += 15
        short_reasons.append(f"RSI overbought {round(rsi_val, 1)}")

    if macd_hist < 0:
        short_score += 10
        short_reasons.append("MACD negative")

    if bs_ratio < 0.7:
        short_score += 5
        short_reasons.append(f"sell pressure {round(1/bs_ratio, 1)}x")

    if patterns.get("flag") == "bear_flag":
        short_score += 10
        short_reasons.append("bear flag pattern")

    # Relative strength for SHORT — stock underperforming = weak hands selling
    if pct_change_today < -0.005:
        short_score += 15
        short_reasons.append(f"relative weakness {round(pct_change_today*100, 1)}%")

    # T1 large-cap bonus — liquid exits, safer for ₹10K capital
    if tier == "T1":
        score += 5
        reasons.append("T1 large-cap — liquid exit")

    # Live ATR% high + volume = real directional move today, not noise
    if live_atr_pct >= 3.0 and vol_confirmed:
        score += 10
        reasons.append(f"live ATR {round(live_atr_pct,1)}% with volume — real move")

    # Live beta > 1.8: high-momentum stock — amplifies the signal both ways
    if live_beta >= 1.8 and patterns["intraday_trend"] == "bullish":
        score += 8
        reasons.append(f"live beta {live_beta} — strong momentum amplifier")

    # Minimum score to trigger = 60/100
    THRESHOLD = 60

    # VIX multiplier: stretch targets on high-volatility days, tighten SL
    vix_mult = 1.2 if config.VIX_LEVEL >= config.VIX_HIGH_THRESHOLD else 1.0

    if score >= THRESHOLD and score > short_score:
        stop_loss = round(current_price - (atr_val * 1.5), 2)
        target    = round(current_price + (atr_val * 1.5 * config.RISK_REWARD_RATIO * vix_mult), 2)
        result.update({
            "signal": "BUY",
            "entry": current_price,
            "target": target,
            "stop_loss": stop_loss,
            "reason": " | ".join(reasons),
            "confidence": score,
            "live_beta": live_beta
        })

    elif short_score >= THRESHOLD and short_score > score:
        stop_loss = round(current_price + (atr_val * 1.5), 2)
        target    = round(current_price - (atr_val * 1.5 * config.RISK_REWARD_RATIO * vix_mult), 2)
        result.update({
            "signal": "SHORT",
            "entry": current_price,
            "target": target,
            "stop_loss": stop_loss,
            "reason": " | ".join(short_reasons),
            "confidence": short_score,
            "live_beta": live_beta
        })

    return result
