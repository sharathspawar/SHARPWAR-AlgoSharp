import json
import os
from datetime import date
from risk import calculate_pnl

STATE_FILE = "data/portfolio_state.json"


def load():
    """Load portfolio state from disk."""
    default = {
        "date": str(date.today()),
        "capital": 10000,
        "profit_pool": 0,
        "score": 0,
        "trades_today": 0,
        "daily_pnl": 0,
        "daily_loss": 0,
        "open_positions": {},
        "trade_history": []
    }
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE) as f:
            state = json.load(f)
        # Reset daily counters if new day
        if state["date"] != str(date.today()):
            state["date"] = str(date.today())
            state["trades_today"] = 0
            state["daily_pnl"] = 0
            state["daily_loss"] = 0
            state["open_positions"] = {}
        return state
    return default


def save(state):
    """Save portfolio state to disk."""
    os.makedirs("data", exist_ok=True)
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2, default=str)


def open_position(state, symbol, direction, entry, qty, target, stop_loss, order_id):
    """Record a new open position."""
    state["open_positions"][symbol] = {
        "direction": direction,
        "entry": entry,
        "qty": qty,
        "target": target,
        "stop_loss": stop_loss,
        "order_id": order_id
    }
    state["trades_today"] += 1
    save(state)
    return state


def close_position(state, symbol, exit_price):
    """Close a position and update P&L and score."""
    if symbol not in state["open_positions"]:
        return state, 0

    pos = state["open_positions"].pop(symbol)
    pnl = calculate_pnl(pos["entry"], exit_price, pos["qty"], pos["direction"])

    state["daily_pnl"] += pnl
    if pnl < 0:
        state["daily_loss"] += abs(pnl)

    # Update profit pool and score
    if pnl > 0:
        state["profit_pool"] += pnl
        state["score"] += int((pnl / 100) * 10)
    else:
        state["score"] -= int((abs(pnl) / 100) * 10)

    # Log trade
    state["trade_history"].append({
        "date": str(date.today()),
        "symbol": symbol,
        "direction": pos["direction"],
        "entry": pos["entry"],
        "exit": exit_price,
        "qty": pos["qty"],
        "pnl": pnl
    })

    save(state)
    return state, pnl


def print_status(state):
    """Print current portfolio status."""
    print(f"\n{'='*45}")
    print(f"  💰 Capital      : ₹{state['capital']:,.2f}")
    print(f"  📈 Profit Pool  : ₹{state['profit_pool']:,.2f}")
    print(f"  📊 Today P&L    : ₹{state['daily_pnl']:,.2f}")
    print(f"  🎮 Score        : {state['score']}")
    print(f"  🔄 Trades Today : {state['trades_today']}")
    if state["open_positions"]:
        print(f"  📌 Open         : {list(state['open_positions'].keys())}")
    print(f"{'='*45}\n")
