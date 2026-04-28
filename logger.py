import logging
import os
from datetime import date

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


def log_signal(symbol, signal):
    msg = (f"SIGNAL | {symbol} | {signal['signal']} | "
           f"Entry: {signal['entry']} | Target: {signal['target']} | "
           f"SL: {signal['stop_loss']} | Score: {signal['confidence']} | "
           f"{signal['reason']}")
    logger.info(msg)


def log_order(symbol, side, qty, order_type, price, order_id):
    logger.info(f"ORDER | {symbol} | {side} | {qty} | {order_type} | ₹{price} | ID:{order_id}")


def log_trade(symbol, direction, entry, exit_price, qty, pnl):
    emoji = "✅" if pnl > 0 else "❌"
    logger.info(f"TRADE {emoji} | {symbol} | {direction} | Entry:{entry} Exit:{exit_price} | Qty:{qty} | P&L:₹{pnl}")


def log_error(msg):
    logger.error(f"ERROR | {msg}")


def log_info(msg):
    logger.info(msg)
