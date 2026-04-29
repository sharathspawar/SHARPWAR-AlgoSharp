"""
AlgoSharp — Autonomous Intraday Trading Bot
Author: Sharath Shivaji Pawar
Broker: Zerodha (Kite Connect)
"""

import asyncio
import uvicorn
from server import app
import time
from datetime import datetime
import config
import portfolio
import logger
from auth import login
from data import get_quotes, get_intraday, get_historical_yfinance, get_nifty_historical
from analysis.signals import generate_signal
from risk import position_size, validate_trade
from executor import place_order, square_off_all

MAX_RECONNECT_ATTEMPTS = 5


def _safe_kite_call(fn, kite_factory, *args, **kwargs):
    """Lesson: MCP/API drops mid-session — retry with re-login before giving up."""
    for attempt in range(MAX_RECONNECT_ATTEMPTS):
        try:
            return fn(*args, **kwargs)
        except Exception as e:
            if attempt == MAX_RECONNECT_ATTEMPTS - 1:
                raise
            logger.log_error(f"Kite call failed (attempt {attempt+1}): {e} — reconnecting...")
            time.sleep(3 * (attempt + 1))
            try:
                kite_factory()
            except Exception:
                pass


def is_market_open():
    now = datetime.now().strftime("%H:%M")
    return config.TRADE_START <= now <= config.SQUARE_OFF_TIME


def is_square_off_time():
    now = datetime.now().strftime("%H:%M")
    return now >= config.SQUARE_OFF_TIME


def monitor_positions(kite, state):
    """Check open positions — exit if target, SL, sell wall growing, or stagnant."""
    if not state["open_positions"]:
        return state

    symbols = list(state["open_positions"].keys())
    quotes = get_quotes(kite, symbols)

    for symbol in symbols:
        pos = state["open_positions"][symbol]
        key = f"{config.EXCHANGE}:{symbol}"
        if key not in quotes:
            continue

        q             = quotes[key]
        current_price = q["last_price"]
        direction     = pos["direction"]
        target        = pos["target"]
        stop_loss     = pos["stop_loss"]
        sell_qty      = q.get("sell_quantity", 0)
        buy_qty       = q.get("buy_quantity", 1)

        exit_reason = None

        # Target / SL check
        if direction == "BUY":
            if current_price >= target:
                exit_reason = "TARGET HIT"
            elif current_price <= stop_loss:
                exit_reason = "STOP LOSS HIT"
        else:
            if current_price <= target:
                exit_reason = "TARGET HIT"
            elif current_price >= stop_loss:
                exit_reason = "STOP LOSS HIT"

        # Lesson: growing sell wall = exit — track consecutive sell wall increases
        if not exit_reason:
            history = pos.setdefault("sell_wall_checks", [])
            history.append(sell_qty)
            if len(history) > config.SELL_WALL_GROW_LIMIT:
                history.pop(0)
            if (len(history) == config.SELL_WALL_GROW_LIMIT
                    and all(history[i] < history[i+1] for i in range(len(history)-1))
                    and sell_qty > buy_qty * 2):
                exit_reason = "SELL WALL GROWING"

        # Lesson: stagnant trade = exit — if no progress toward target after N checks
        if not exit_reason:
            pos["check_count"] = pos.get("check_count", 0) + 1
            if pos["check_count"] >= config.STAGNANT_CHECKS_LIMIT:
                distance_total  = abs(target - pos["entry"])
                distance_moved  = abs(current_price - pos["entry"]) if direction == "BUY" else abs(pos["entry"] - current_price)
                if distance_total > 0 and (distance_moved / distance_total) < 0.3:
                    exit_reason = "STAGNANT — no progress"

        if exit_reason:
            exit_type = "SELL" if direction == "BUY" else "BUY"
            order_id = place_order(kite, symbol, exit_type, pos["qty"])
            if order_id:
                state, pnl = portfolio.close_position(state, symbol, current_price)
                logger.log_trade(symbol, direction, pos["entry"], current_price, pos["qty"], pnl)
                icon = "🎯" if "TARGET" in exit_reason else ("📊" if "WALL" in exit_reason else ("⏸" if "STAGNANT" in exit_reason else "🛑"))
                print(f"\n{icon} {exit_reason}: {symbol} | P&L: ₹{pnl}")
                portfolio.print_status(state)

    return state


def scan_and_trade(kite, state):
    """Scan all watchlist stocks and place trades on signals."""
    # Lesson: no new entries after 1:30 PM — not enough time to recover a bad trade
    now_hm = datetime.now().strftime("%H:%M")
    if now_hm >= config.ENTRY_CUTOFF_TIME:
        logger.log_info(f"Entry cutoff {config.ENTRY_CUTOFF_TIME} reached — skipping new trades")
        return state

    logger.log_info(f"Scanning {len(config.WATCHLIST)} stocks...")

    # Fetch NIFTY50 once per scan cycle — used for live beta computation in all signals
    try:
        df_nifty = get_nifty_historical()
    except Exception as e:
        logger.log_error(f"NIFTY fetch failed: {e} — using beta=1.0 fallback")
        df_nifty = None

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

            # Generate signal (passes NIFTY data for live beta computation)
            signal = generate_signal(symbol, df_daily, df_intraday, quote, df_nifty=df_nifty)
            logger.log_signal(symbol, signal)

            if signal["signal"] == "NONE":
                continue

            # Validate risk rules
            ok, errors = validate_trade(signal, state)
            if not ok:
                logger.log_info(f"Trade blocked {symbol}: {errors}")
                continue

            # Calculate position size using live beta from signal (high-beta = smaller qty)
            qty = position_size(state["capital"], signal["entry"], signal["stop_loss"],
                                live_beta=signal.get("live_beta", 1.0))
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


async def trading_loop(kite, state):
    """The core trading loop, now running as an async task."""
    logger.log_info("AlgoSharp Trading Loop started")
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

            await asyncio.sleep(config.SCAN_INTERVAL)

    except asyncio.CancelledError:
        logger.log_info("Trading loop cancelled")
    except Exception as e:
        logger.log_error(f"Trading loop error: {e}")
    finally:
        print("\n\n🛑 Bot stopping...")
        # square_off_all(kite)  # Optional: depends on if we want to square off on every stop
        portfolio.print_status(state)


async def run():
    print("="*50)
    print("  🚀 AlgoSharp — Starting up")
    print("="*50)

    import server
    state = portfolio.load()
    
    # Configure and start the web server
    config_uvicorn = uvicorn.Config(app, host="0.0.0.0", port=8000, log_level="info")
    srv = uvicorn.Server(config_uvicorn)

    # Start the server in the background
    server_task = asyncio.create_task(srv.serve())
    
    try:
        # Note: login() might be blocking
        kite = login()
        server.set_kite(kite)
        portfolio.print_status(state)
        logger.log_info("AlgoSharp logged in")
        
        # Run the trading loop
        await trading_loop(kite, state)
    except Exception as e:
        logger.log_error(f"Startup error: {e}")
        # Keep server running even if login fails
        await server_task
    
    await server_task


if __name__ == "__main__":
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        pass
