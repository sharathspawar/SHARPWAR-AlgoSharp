import config


def position_size(capital, entry, stop_loss, symbol=None):
    """
    Calculate position size with beta adjustment.
    High-beta stocks (T3, beta>1.8) get smaller qty — they move faster
    and a gap can blow past the SL, so we size more conservatively.
    """
    risk_per_share = abs(entry - stop_loss)
    if risk_per_share == 0:
        return 0

    # Beta adjustment from Power 100 universe data
    beta = 1.0
    if symbol and symbol in config.STOCK_UNIVERSE:
        beta = config.STOCK_UNIVERSE[symbol][1]

    # Reduce allowed risk for high-beta stocks to protect against gap risk
    if beta >= 2.0:
        effective_risk = config.MAX_RISK_PER_TRADE * 0.7   # 30% smaller
    elif beta >= 1.7:
        effective_risk = config.MAX_RISK_PER_TRADE * 0.85  # 15% smaller
    else:
        effective_risk = config.MAX_RISK_PER_TRADE

    qty = int(effective_risk / risk_per_share)
    max_qty = int(capital / entry)
    return min(qty, max_qty)


def validate_trade(signal, portfolio):
    """Check all risk rules before allowing a trade."""
    errors = []

    if portfolio["daily_loss"] >= config.MAX_DAILY_LOSS:
        errors.append(f"Daily loss limit ₹{config.MAX_DAILY_LOSS} hit — trading stopped")

    if portfolio["trades_today"] >= config.MAX_TRADES_PER_DAY:
        errors.append(f"Max trades per day ({config.MAX_TRADES_PER_DAY}) reached")

    if signal["signal"] == "NONE":
        errors.append("No signal")

    if signal.get("entry") and signal.get("stop_loss"):
        risk = abs(signal["entry"] - signal["stop_loss"])
        reward = abs(signal["target"] - signal["entry"])
        if risk > 0 and (reward / risk) < config.RISK_REWARD_RATIO:
            errors.append(f"R:R {round(reward/risk, 1)} below minimum {config.RISK_REWARD_RATIO}")

    if signal["symbol"] in portfolio["open_positions"]:
        errors.append(f"Already have open position in {signal['symbol']}")

    return len(errors) == 0, errors


def calculate_pnl(entry, exit_price, qty, direction="BUY"):
    """Calculate P&L for a closed trade."""
    if direction == "BUY":
        return round((exit_price - entry) * qty, 2)
    else:  # SHORT
        return round((entry - exit_price) * qty, 2)
