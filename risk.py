import config


def position_size(capital, entry, stop_loss, live_beta=1.0):
    """
    Calculate position size with live beta adjustment.
    live_beta is computed fresh each day from 60-day returns vs NIFTY50.
    High-beta stocks get smaller qty — gap risk is proportionally higher.
    """
    risk_per_share = abs(entry - stop_loss)
    if risk_per_share == 0:
        return 0

    # Reduce allowed risk for high-beta stocks to protect against gap risk
    if live_beta >= 2.0:
        effective_risk = config.MAX_RISK_PER_TRADE * 0.7   # 30% smaller
    elif live_beta >= 1.7:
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
