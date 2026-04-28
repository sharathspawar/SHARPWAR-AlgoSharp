"""
AlgoSharp — Autonomous Intraday Trading Bot
Author: Sharath Shivaji Pawar
Broker: Zerodha (Kite Connect)
"""

import time
from datetime import datetime
import config
import portfolio
import logger
from auth import login
from data import get_quotes, get_intraday, get_historical_yfinance
from analysis.signals import generate_signal
from risk import position_size, validate_trade
from executor import place_order, square_off_all


def is_market_open():
    now = datetime.now().strftime("%H:%M")
    return config.TRADE_START <= now <= config.SQUARE_OFF_TIME


def is_square_off_time():
    now = datetime.now().strftime("%H:%M")
    return now >= config.SQUARE_OFF_TIME


def monitor_positions(kite, state):
    """Check open positions — exit if target or SL hit."""
    if not state["open_positions"]:
        return state

    symbols = list(state["open_positions"].keys())
    quotes = get_quotes(kite, symbols)

    for symbol in symbols:
        pos = state["open_positions"][symbol]
        key = f"{config.EXCHANGE}:{symbol}"
        if key not in quotes:
            continue

        current_price = quotes[key]["last_price"]
        direction = pos["direction"]
        target = pos["target"]
        stop_loss = pos["stop_loss"]

        exit_reason = None

        if direction == "BUY":
            if current_price >= target:
                exit_reason = "TARGET HIT"
            elif current_price <= stop_loss:
                exit_reason = "STOP LOSS HIT"
        else:  # SHORT
            if current_price <= target:
                exit_reason = "TARGET HIT"
            elif current_price >= stop_loss:
                exit_reason = "STOP LOSS HIT"

        if exit_reason:
            exit_type = "SELL" if direction == "BUY" else "BUY"
            order_id = place_order(kite, symbol, exit_type, pos["qty"])
            if order_id:
                state, pnl = portfolio.close_position(state, symbol, current_price)
                logger.log_trade(symbol, direction, pos["entry"], current_price, pos["qty"], pnl)
                print(f"\n{'🎯' if 'TARGET' in exit_reason else '🛑'} {exit_reason}: {symbol} | P&L: ₹{pnl}")
                portfolio.print_status(state)

    return state


def scan_and_trade(kite, state):
    """Scan all watchlist stocks and place trades on signals."""
    logger.log_info(f"Scanning {len(config.WATCHLIST)} stocks...")

    for symbol in config.WATCHLIST:
        # Skip if already in position
        if symbol in state["open_positions"]:
            continue

        try:
            # Fetch data
            df_daily    = get_historical_yfinance(symbol, interval="1d", period="3mo")
            df_intraday = get_intraday(kite, symbol, interval="5minute")
            quotes      = get_quotes(kite, [symbol])
            quote       = quotes.get(f"{config.EXCHANGE}:{symbol}", {})

            if df_intraday.empty or len(df_intraday) < 10:
                continue

            # Generate signal
            signal = generate_signal(symbol, df_daily, df_intraday, quote)
            logger.log_signal(symbol, signal)

            if signal["signal"] == "NONE":
                continue

            # Validate risk rules
            ok, errors = validate_trade(signal, state)
            if not ok:
                logger.log_info(f"Trade blocked {symbol}: {errors}")
                continue

            # Calculate position size
            qty = position_size(state["capital"], signal["entry"], signal["stop_loss"])
            if qty <= 0:
                logger.log_info(f"Position size 0 for {symbol}, skipping")
                continue

            # Place order
            tx_type = "BUY" if signal["signal"] == "BUY" else "SELL"
            order_id = place_order(kite, symbol, tx_type, qty)

            if order_id:
                state = portfolio.open_position(
                    state, symbol,
                    signal["signal"],
                    signal["entry"], qty,
                    signal["target"],
                    signal["stop_loss"],
                    order_id
                )
                print(f"\n{'🟢' if tx_type == 'BUY' else '🔴'} {signal['signal']} {symbol} | "
                      f"Qty:{qty} @ ₹{signal['entry']} | "
                      f"Target:₹{signal['target']} | SL:₹{signal['stop_loss']} | "
                      f"Confidence:{signal['confidence']}%")

        except Exception as e:
            logger.log_error(f"Error scanning {symbol}: {e}")

    return state


def run():
    print("="*50)
    print("  🚀 AlgoSharp — Starting up")
    print("="*50)

    kite  = login()
    state = portfolio.load()
    portfolio.print_status(state)

    logger.log_info("AlgoSharp started")

    try:
        while True:
            now = datetime.now().strftime("%H:%M:%S")

            if is_square_off_time():
                print(f"\n⏰ {now} — Square-off time! Closing all positions...")
                square_off_all(kite)
                state["open_positions"] = {}
                portfolio.save(state)
                portfolio.print_status(state)
                logger.log_info("All positions squared off. Bot stopping.")
                break

            if is_market_open():
                # Monitor existing positions first
                state = monitor_positions(kite, state)

                # Scan for new opportunities
                state = scan_and_trade(kite, state)

                print(f"  ⏱  {now} | Open: {list(state['open_positions'].keys()) or 'None'} | "
                      f"P&L: ₹{state['daily_pnl']:.2f} | Score: {state['score']}")
            else:
                print(f"  💤 {now} — Market not open yet. Waiting...")

            time.sleep(config.SCAN_INTERVAL)

    except KeyboardInterrupt:
        print("\n\n🛑 Bot stopped manually")
        print("Squaring off all open positions...")
        square_off_all(kite)
        portfolio.print_status(state)


if __name__ == "__main__":
    run()
