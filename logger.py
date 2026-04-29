import logging
import os
from datetime import date
import asyncio
from collections import deque

os.makedirs("logs", exist_ok=True)
log_file = f"logs/algosharp_{date.today()}.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("AlgoSharp")

# WebSocket Broadcasting State
# We store a deque of recent logs so new clients can see some history
recent_logs = deque(maxlen=100)
# A set of asyncio.Queues, one for each connected WebSocket client
connected_clients = set()

def broadcast_log(msg):
    """Internal helper to push logs to recent_logs and all connected clients."""
    recent_logs.append(msg)
    for q in connected_clients:
        try:
            # non-blocking put_nowait
            q.put_nowait(msg)
        except asyncio.QueueFull:
            # If a client is too slow, we just drop the message for them
            pass
        except Exception:
            pass

def log_signal(symbol, signal):
    msg = (f"SIGNAL | {symbol} | {signal['signal']} | "
           f"Entry: {signal['entry']} | Target: {signal['target']} | "
           f"SL: {signal['stop_loss']} | Score: {signal['confidence']} | "
           f"{signal['reason']}")
    logger.info(msg)
    broadcast_log(f"📡 {msg}")


def log_order(symbol, side, qty, order_type, price, order_id):
    msg = f"ORDER | {symbol} | {side} | {qty} | {order_type} | ₹{price} | ID:{order_id}"
    logger.info(msg)
    broadcast_log(f"📝 {msg}")


def log_trade(symbol, direction, entry, exit_price, qty, pnl):
    emoji = "✅" if pnl > 0 else "❌"
    msg = f"TRADE {emoji} | {symbol} | {direction} | Entry:{entry} Exit:{exit_price} | Qty:{qty} | P&L:₹{pnl}"
    logger.info(msg)
    broadcast_log(msg)


def log_error(msg):
    full_msg = f"ERROR | {msg}"
    logger.error(full_msg)
    broadcast_log(f"🔴 {full_msg}")


def log_info(msg):
    logger.info(msg)
    broadcast_log(f"ℹ️ {msg}")
