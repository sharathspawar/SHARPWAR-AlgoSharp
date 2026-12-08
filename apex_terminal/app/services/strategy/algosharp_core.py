"""
AlgoSharp Core Strategy
3-layer signal engine ported into the Apex StrategyBase framework.

Layer 1 — Supply & Demand zones (daily candles, multi-touch validation)
Layer 2 — Chart patterns + 8 indicators (EMA, RSI, MACD, ATR, VWAP, BB)
Layer 3 — Volume confirmation + live buy/sell pressure

Exit monitoring (on every tick):
  • Target hit / SL hit
  • Sell wall growing 3 consecutive checks  (lesson: COALINDIA trade)
  • Stagnation: no 30% progress toward target in 30 min  (lesson: dead trade)
"""

from __future__ import annotations

import pandas as pd
from datetime import datetime
from decimal import Decimal
from typing import Optional, Dict, Any

from app.services.strategy.base import StrategyBase
from app.schemas.market import Tick, OHLCV
from app.schemas.strategy import Signal
from app.models.order import Order
from app.services.analysis.indicators import add_all_indicators, compute_beta
from app.services.analysis.supply_demand import find_zones, get_nearest_zone
from app.services.analysis.volume import is_volume_confirmed, buy_sell_pressure
from app.services.analysis.patterns import get_all_patterns
from app.core.trading_config import (
    SECTOR_MAP, STOCK_UNIVERSE,
    RISK_REWARD_RATIO, SIGNAL_SCORE_THRESHOLD,
    GAP_UP_THRESHOLD, SELL_WALL_GROW_CHECKS, STAGNANT_MINUTES,
    BETA_REDUCE_HIGH, BETA_REDUCE_MID, MAX_RISK_PER_TRADE,
    VIX_HIGH_THRESHOLD, USDINR_IT_THRESHOLD,
    TRADE_START, ENTRY_CUTOFF, SQUARE_OFF_TIME,
    INTRADAY_CANDLES, HISTORICAL_DAYS,
)
import structlog

from app.services.backtest.clock import WallClock

logger = structlog.get_logger()

# ── Helpers ────────────────────────────────────────────────────────────────

def _beta_adjusted_qty(capital: Decimal, entry: Decimal, stop_loss: Decimal,
                        live_beta: float, max_risk: Decimal) -> int:
    """Position size with live-beta risk reduction."""
    risk_per_share = abs(float(entry) - float(stop_loss))
    if risk_per_share == 0:
        return 0

    if live_beta >= BETA_REDUCE_HIGH:
        effective_risk = float(max_risk) * 0.70
    elif live_beta >= BETA_REDUCE_MID:
        effective_risk = float(max_risk) * 0.85
    else:
        effective_risk = float(max_risk)

    qty = int(effective_risk / risk_per_share)
    max_qty = int(float(capital) / float(entry))
    return max(0, min(qty, max_qty))


def _is_trade_window(now: datetime) -> bool:
    hm = now.strftime("%H:%M")
    return TRADE_START <= hm < ENTRY_CUTOFF


def _is_square_off_time(now: datetime) -> bool:
    return now.strftime("%H:%M") >= SQUARE_OFF_TIME


def _generate_signal(
    symbol: str,
    df_daily: pd.DataFrame,
    df_intraday: pd.DataFrame,
    quote: dict,
    df_nifty: Optional[pd.DataFrame],
    vix_level: float,
    usdinr: float,
    score_threshold: float = SIGNAL_SCORE_THRESHOLD,
) -> dict:
    """
    3-layer signal scorer. Returns a dict with signal, entry, target,
    stop_loss, reason, confidence (0-100), live_beta.
    All config injected as explicit params — no global state.
    """
    result = dict(symbol=symbol, signal="NONE", entry=None, target=None,
                  stop_loss=None, reason="", confidence=0, live_beta=1.0)

    if df_daily.empty or df_intraday.empty:
        result["reason"] = "No data"
        return result

    current_price = df_intraday["close"].iloc[-1]
    prev_close    = quote.get("ohlc", {}).get("close", current_price)
    today_open    = quote.get("ohlc", {}).get("open", current_price)
    gap_up_pct    = (today_open - prev_close) / prev_close if prev_close else 0
    is_gap_up     = gap_up_pct > GAP_UP_THRESHOLD
    pct_chg       = (current_price - prev_close) / prev_close if prev_close else 0

    df_daily    = add_all_indicators(df_daily)
    df_intraday = add_all_indicators(df_intraday)

    # Layer 1: Supply & Demand
    demand_zones, supply_zones = find_zones(df_daily)
    nearest_demand, nearest_supply = get_nearest_zone(current_price, demand_zones, supply_zones)

    # Layer 2: Patterns & Indicators
    patterns  = get_all_patterns(df_daily, df_intraday)
    rsi_val   = df_intraday["rsi"].iloc[-1]
    macd_hist = df_intraday["macd_hist"].iloc[-1]
    ema9      = df_intraday["ema9"].iloc[-1]
    ema21     = df_intraday["ema21"].iloc[-1]
    vwap_val  = df_intraday["vwap"].iloc[-1]
    atr_val   = df_intraday["atr"].iloc[-1]

    # Layer 3: Volume
    vol_confirmed = is_volume_confirmed(df_intraday)
    bs_ratio      = buy_sell_pressure(quote)

    live_atr_pct = (atr_val / current_price * 100) if current_price > 0 else 0
    live_beta    = compute_beta(df_daily, df_nifty) if (df_nifty is not None and not df_nifty.empty) else 1.0

    tier     = STOCK_UNIVERSE.get(symbol, ("T2", ""))[0]
    sector   = SECTOR_MAP.get(symbol, "")
    vix_mult = 1.2 if vix_level >= VIX_HIGH_THRESHOLD else 1.0

    # Per-ingredient points, recorded for research (docs/experiments); not used for decisions.
    buy_parts: Dict[str, int] = {}
    short_parts: Dict[str, int] = {}

    # ── BUY scoring ───────────────────────────────────────────────────────
    score   = 0
    reasons = []

    if patterns["intraday_trend"] == "bullish":
        score += 20; reasons.append("intraday uptrend"); buy_parts['trend'] = 20

    if nearest_demand and abs(current_price - nearest_demand["high"]) / current_price < 0.01:
        score += 25; reasons.append(f"near demand zone ₹{nearest_demand['low']}-{nearest_demand['high']}"); buy_parts['demand_zone'] = 25

    if ema9 > ema21:
        score += 10; reasons.append("EMA9 > EMA21"); buy_parts['ema_cross'] = 10

    if current_price > vwap_val:
        score += 10; reasons.append("above VWAP"); buy_parts['vwap'] = 10

    if 40 < rsi_val < 65:
        score += 10; reasons.append(f"RSI {round(rsi_val, 1)} healthy"); buy_parts['rsi_mid'] = 10

    if macd_hist > 0:
        score += 10; reasons.append("MACD positive"); buy_parts['macd'] = 10

    if vol_confirmed:
        score += 10; reasons.append("volume confirmed"); buy_parts['volume'] = 10

    if bs_ratio > 1.5:
        score += 5; reasons.append(f"buy pressure {bs_ratio}x"); buy_parts['depth_pressure'] = 5

    if patterns.get("flag") == "bull_flag":
        score += 10; reasons.append("bull flag pattern"); buy_parts['flag'] = 10

    if pct_chg > 0.01:
        score += 15; reasons.append(f"relative strength +{round(pct_chg*100, 1)}%"); buy_parts['pct_chg_1pct'] = 15

    # Dual-list signal (NSE lesson): vol leader AND gainer = highest conviction
    if pct_chg > 0.015 and vol_confirmed:
        score += 20; reasons.append("dual-list: vol leader + gainer"); buy_parts['dual_list'] = 20

    if sector == "IT" and usdinr >= USDINR_IT_THRESHOLD:
        score += 10; reasons.append(f"IT tailwind USDINR={usdinr}"); buy_parts['it_usdinr'] = 10

    if vix_level >= VIX_HIGH_THRESHOLD:
        score += 5; reasons.append(f"VIX={vix_level} elevated"); buy_parts['vix'] = 5

    if tier == "T1":
        score += 5; reasons.append("T1 large-cap liquid exit"); buy_parts['tier1'] = 5

    if live_atr_pct >= 3.0 and vol_confirmed:
        score += 10; reasons.append(f"live ATR {round(live_atr_pct, 1)}% with volume"); buy_parts['atr_volume'] = 10

    if live_beta >= 1.8 and patterns["intraday_trend"] == "bullish":
        score += 8; reasons.append(f"live beta {live_beta} momentum amplifier"); buy_parts['beta_trend'] = 8

    # Gap-up without volume = trap (lesson: gap-up dump days)
    if is_gap_up and not vol_confirmed:
        score -= 30; reasons.append(f"gap-up {round(gap_up_pct*100, 1)}% without volume — risky"); buy_parts['gapup_novol'] = -30

    # ── SHORT scoring ─────────────────────────────────────────────────────
    short_score   = 0
    short_reasons = []

    if patterns["intraday_trend"] == "bearish":
        short_score += 20; short_reasons.append("intraday downtrend"); short_parts['trend'] = 20

    if nearest_supply and abs(nearest_supply["low"] - current_price) / current_price < 0.01:
        short_score += 25; short_reasons.append(f"near supply zone ₹{nearest_supply['low']}-{nearest_supply['high']}"); short_parts['supply_zone'] = 25

    if ema9 < ema21:
        short_score += 10; short_reasons.append("EMA9 < EMA21"); short_parts['ema_cross'] = 10

    if current_price < vwap_val:
        short_score += 10; short_reasons.append("below VWAP"); short_parts['vwap'] = 10

    if rsi_val > 70:
        short_score += 15; short_reasons.append(f"RSI overbought {round(rsi_val, 1)}"); short_parts['rsi_overbought'] = 15

    if macd_hist < 0:
        short_score += 10; short_reasons.append("MACD negative"); short_parts['macd'] = 10

    if bs_ratio < 0.7:
        short_score += 5; short_reasons.append(f"sell pressure {round(1/bs_ratio, 1)}x"); short_parts['depth_pressure'] = 5

    if patterns.get("flag") == "bear_flag":
        short_score += 10; short_reasons.append("bear flag pattern"); short_parts['flag'] = 10

    if pct_chg < -0.005:
        short_score += 15; short_reasons.append(f"relative weakness {round(pct_chg*100, 1)}%"); short_parts['pct_chg_weak'] = 15

    result["components"] = {"buy": buy_parts, "short": short_parts, "buy_score": score, "short_score": short_score}

    # ── Resolve ───────────────────────────────────────────────────────────
    if score >= score_threshold and score > short_score:
        sl     = round(current_price - (atr_val * 1.5), 2)
        target = round(current_price + (atr_val * 1.5 * RISK_REWARD_RATIO * vix_mult), 2)
        result.update(signal="BUY", entry=current_price, target=target,
                      stop_loss=sl, reason=" | ".join(reasons),
                      confidence=score, live_beta=live_beta)

    elif short_score >= score_threshold and short_score > score:
        sl     = round(current_price + (atr_val * 1.5), 2)
        target = round(current_price - (atr_val * 1.5 * RISK_REWARD_RATIO * vix_mult), 2)
        result.update(signal="SHORT", entry=current_price, target=target,
                      stop_loss=sl, reason=" | ".join(short_reasons),
                      confidence=short_score, live_beta=live_beta)

    return result


# ── Strategy class ────────────────────────────────────────────────────────

class AlgoSharpCore(StrategyBase):
    """
    Drop-in StrategyBase implementation using the 3-layer AlgoSharp signal engine.

    Config keys:
        symbol          : str   — e.g. "ATHERENERG"
        capital         : float — available capital (INR)
        max_risk        : float — max loss per trade (INR), default 200
        vix_level       : float — India VIX for the day
        usdinr          : float — USD/INR for the day
    """

    MIN_INTRADAY_CANDLES = 20
    SIGNAL_COOLDOWN_MINS = 30

    def __init__(self, strategy_id: str, config: Dict[str, Any]):
        super().__init__(strategy_id, config)
        self.symbol   = config["symbol"]
        self.capital  = Decimal(str(config.get("capital", 10_000)))
        self.max_risk = Decimal(str(config.get("max_risk", MAX_RISK_PER_TRADE)))

        # Candle buffers (populated from data ingestion service)
        self.daily_df    = pd.DataFrame()
        self.intraday_df = pd.DataFrame()
        self.nifty_df    = pd.DataFrame()

        # Latest tick for buy/sell pressure in on_candle
        self.last_tick: Optional[Tick] = None

        # Open position state (None = flat)
        self._position: Optional[dict] = None

        self._last_signal_time: Optional[datetime] = None

        # Trade-frequency controls. Defaults reproduce the original behaviour.
        #   score_threshold    minimum setup score (SIGNAL_SCORE_THRESHOLD = 60)
        #   max_trades_per_day entries per symbol per day (None = unlimited)
        #   min_target_pct     skip setups whose target is closer than this fraction of price
        self.score_threshold = float(config.get("score_threshold", SIGNAL_SCORE_THRESHOLD))
        self.max_trades_per_day = config.get("max_trades_per_day")
        self.min_target_pct = float(config.get("min_target_pct", 0.0))
        self._trade_day = None
        self._trades_today = 0

        # Time source: wall clock live; the backtester injects a simulated clock.
        self.clock = config.get("clock") or WallClock()

    # ── Seed methods (called once at market open) ─────────────────────────

    def set_daily_df(self, df: pd.DataFrame) -> None:
        """Seed 90-day daily OHLCV. Call once before market open."""
        self.daily_df = df.tail(HISTORICAL_DAYS)

    def set_nifty_df(self, df: pd.DataFrame) -> None:
        """Seed 90-day NIFTY50 daily OHLCV for live beta computation."""
        self.nifty_df = df

    # ── StrategyBase interface ────────────────────────────────────────────

    async def on_tick(self, tick: Tick) -> Optional[Signal]:
        """Update live price state and check for exit conditions."""
        if not self.active or tick.symbol != self.symbol:
            return None

        self.last_tick = tick

        # Square-off time — force exit
        if _is_square_off_time(self.clock.now()) and self._position:
            return self._build_exit_signal(tick, "SQUARE_OFF_TIME")

        if not self._position:
            return None

        pos           = self._position
        current_price = float(tick.ltp)
        direction     = pos["direction"]
        target        = pos["target"]
        stop_loss     = pos["stop_loss"]
        sell_qty      = tick.ask_qty or 0
        buy_qty       = tick.bid_qty or 1

        # Target / SL
        if direction == "BUY":
            if current_price >= target:
                return self._build_exit_signal(tick, "TARGET_HIT")
            if current_price <= stop_loss:
                return self._build_exit_signal(tick, "SL_HIT")
        else:
            if current_price <= target:
                return self._build_exit_signal(tick, "TARGET_HIT")
            if current_price >= stop_loss:
                return self._build_exit_signal(tick, "SL_HIT")

        # Sell wall growing (lesson: COALINDIA — 3 consecutive increases = exit)
        history = pos.setdefault("sell_wall_history", [])
        history.append(sell_qty)
        if len(history) > SELL_WALL_GROW_CHECKS:
            history.pop(0)
        if (len(history) == SELL_WALL_GROW_CHECKS
                and all(history[i] < history[i+1] for i in range(SELL_WALL_GROW_CHECKS - 1))
                and sell_qty > buy_qty * 2):
            return self._build_exit_signal(tick, "SELL_WALL_GROWING")

        # Stagnation (lesson: dead trade = free up capital): no 30% progress toward target after
        # STAGNANT_MINUTES. This used to count ticks (STAGNANT_CHECKS=6), which closed trades
        # about 6 seconds after entry on a live feed and after ~1 bar in backtests.
        opened_at = pos.get("opened_at")
        if opened_at is not None and (self.clock.now() - opened_at).total_seconds() >= STAGNANT_MINUTES * 60:
            dist_total = abs(target - pos["entry"])
            dist_moved = abs(current_price - pos["entry"])
            if dist_total > 0 and (dist_moved / dist_total) < 0.3:
                return self._build_exit_signal(tick, "STAGNANT")

        return None

    async def on_candle(self, candle: OHLCV) -> Optional[Signal]:
        """Append intraday candle, run 3-layer analysis, return signal if triggered."""
        if not self.active or candle.symbol != self.symbol:
            return None

        # Build row and append to intraday buffer
        row = pd.DataFrame([{
            "open": float(candle.open), "high": float(candle.high),
            "low":  float(candle.low),  "close": float(candle.close),
            "volume": candle.volume,
        }], index=[candle.timestamp])
        self.intraday_df = pd.concat([self.intraday_df, row]).tail(INTRADAY_CANDLES)

        if len(self.intraday_df) < self.MIN_INTRADAY_CANDLES:
            return None

        now = self.clock.now()
        if not _is_trade_window(now):
            return None

        if self._position:
            return None

        if self._last_signal_time:
            elapsed_min = (now - self._last_signal_time).total_seconds() / 60
            if elapsed_min < self.SIGNAL_COOLDOWN_MINS:
                return None

        if self.daily_df.empty:
            logger.warning("AlgoSharpCore: daily_df empty, skipping signal", symbol=self.symbol)
            return None

        # Build quote from last tick for buy/sell pressure
        quote = self._build_quote()

        sig = _generate_signal(
            symbol    = self.symbol,
            df_daily  = self.daily_df,
            df_intraday = self.intraday_df,
            quote     = quote,
            df_nifty  = self.nifty_df if not self.nifty_df.empty else None,
            vix_level = self.config.get("vix_level", 18.0),
            usdinr    = self.config.get("usdinr", 96.0),
            score_threshold = self.score_threshold,
        )

        if sig["signal"] == "NONE":
            return None

        # Trade-frequency controls (all off by default = original behaviour).
        if self.min_target_pct > 0 and sig["entry"]:
            move = abs(float(sig["target"]) - float(sig["entry"])) / float(sig["entry"])
            if move < self.min_target_pct:
                return None
        if self.max_trades_per_day is not None:
            if self._trade_day != now.date():
                self._trade_day, self._trades_today = now.date(), 0
            if self._trades_today >= self.max_trades_per_day:
                return None

        entry = Decimal(str(sig["entry"]))
        sl    = Decimal(str(sig["stop_loss"]))
        qty   = _beta_adjusted_qty(self.capital, entry, sl,
                                    sig["live_beta"], self.max_risk)
        if qty <= 0:
            logger.info("AlgoSharpCore: qty=0, skipping", symbol=self.symbol,
                        beta=sig["live_beta"])
            return None

        self._last_signal_time = now
        if self.max_trades_per_day is not None:
            self._trades_today += 1
        action = "BUY" if sig["signal"] == "BUY" else "SELL"

        # Store pending position metadata so on_tick can monitor it
        self._position = {
            "direction": action,
            "entry":     sig["entry"],
            "target":    sig["target"],
            "stop_loss": sig["stop_loss"],
            "qty":       qty,
            "opened_at": now,
        }

        logger.info("AlgoSharpCore signal", symbol=self.symbol, action=action,
                    entry=sig["entry"], target=sig["target"], sl=sig["stop_loss"],
                    qty=qty, confidence=sig["confidence"], reason=sig["reason"])

        return Signal(
            strategy_id  = self.strategy_id,
            symbol       = self.symbol,
            action       = action,
            order_type   = "MARKET",
            price        = entry,
            sl_price     = sl,
            target_price = Decimal(str(sig["target"])),
            quantity     = qty,
            # The score can exceed 100 (strong setups score ~180); Signal requires confidence <= 1.
            confidence   = min(1.0, round(sig["confidence"] / 100.0, 2)),
            reason       = sig["reason"],
            timestamp    = candle.timestamp,
        )

    async def on_order_update(self, order: Order) -> None:
        if order.status.value in ("FILLED", "CANCELLED", "REJECTED"):
            logger.info("AlgoSharpCore order update", strategy_id=self.strategy_id,
                        symbol=self.symbol, status=order.status)
        # If fill confirmed, position is already set by on_candle.
        # On cancel/reject, clear pending position.
        if order.status.value in ("CANCELLED", "REJECTED") and self._position:
            entry = self._position.get("entry")
            if entry and abs(float(order.price or 0) - entry) < 0.01:
                self._position = None

    def on_position_closed(self) -> None:
        """The broker closed the position (e.g. its resting stop fired): stop monitoring it."""
        self._position = None

    def get_state(self) -> dict:
        return {
            "strategy_id":       self.strategy_id,
            "symbol":            self.symbol,
            "active":            self.active,
            "position":          self._position,
            "intraday_candles":  len(self.intraday_df),
            "daily_candles":     len(self.daily_df),
            "last_signal_time":  self._last_signal_time.isoformat() if self._last_signal_time else None,
        }

    def reset(self) -> None:
        self.intraday_df       = pd.DataFrame()
        self._position         = None
        self._last_signal_time = None
        self.last_tick         = None

    # ── Private helpers ───────────────────────────────────────────────────

    def _build_exit_signal(self, tick: Tick, reason: str) -> Signal:
        pos    = self._position
        qty    = pos["qty"] if pos else 1
        action = "EXIT_LONG" if (pos and pos["direction"] == "BUY") else "EXIT_SHORT"
        self._position = None
        return Signal(
            strategy_id = self.strategy_id,
            symbol      = self.symbol,
            action      = action,
            order_type  = "MARKET",
            quantity    = qty,
            confidence  = 1.0,
            reason      = reason,
            timestamp   = tick.timestamp,
        )

    def _build_quote(self) -> dict:
        """Build a minimal quote dict from last tick for buy/sell pressure."""
        if not self.last_tick:
            return {}
        return {
            "last_price":   float(self.last_tick.ltp),
            "buy_quantity":  self.last_tick.bid_qty or 0,
            "sell_quantity": self.last_tick.ask_qty or 0,
            "ohlc": {
                "open":  float(self.last_tick.open),
                "close": float(self.last_tick.close),
            },
        }
