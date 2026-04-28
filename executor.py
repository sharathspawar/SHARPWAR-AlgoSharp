from kiteconnect import KiteConnect
import config
import logger


def place_order(kite, symbol, transaction_type, quantity, order_type="MARKET", price=None, trigger_price=None, tag="ALGOSHARP"):
    """Place a MIS intraday order."""
    try:
        params = {
            "variety": kite.VARIETY_REGULAR,
            "exchange": config.EXCHANGE,
            "tradingsymbol": symbol,
            "transaction_type": transaction_type,
            "quantity": quantity,
            "product": kite.PRODUCT_MIS,
            "order_type": order_type,
            "validity": kite.VALIDITY_DAY,
            "tag": tag
        }
        if price:
            params["price"] = price
        if trigger_price:
            params["trigger_price"] = trigger_price

        order_id = kite.place_order(**params)
        logger.log_order(symbol, transaction_type, quantity, order_type, price, order_id)
        return order_id

    except Exception as e:
        logger.log_error(f"Order failed {symbol} {transaction_type}: {e}")
        return None


def place_bracket(kite, symbol, transaction_type, quantity, entry, target, stop_loss):
    """Place entry order + SL order + target order as separate orders."""
    entry_id = place_order(kite, symbol, transaction_type, quantity, "MARKET")

    if not entry_id:
        return None, None, None

    # Opposite side for exit
    exit_type = "SELL" if transaction_type == "BUY" else "BUY"

    sl_id = place_order(kite, symbol, exit_type, quantity, "SL-M",
                        trigger_price=stop_loss, tag="ALGOSHARP_SL")

    target_id = place_order(kite, symbol, exit_type, quantity, "LIMIT",
                            price=target, tag="ALGOSHARP_TARGET")

    return entry_id, sl_id, target_id


def cancel_order(kite, order_id):
    """Cancel a pending order."""
    try:
        kite.cancel_order(variety=kite.VARIETY_REGULAR, order_id=order_id)
        logger.log_order("CANCEL", "", 0, "", 0, order_id)
        return True
    except Exception as e:
        logger.log_error(f"Cancel failed {order_id}: {e}")
        return False


def square_off_all(kite):
    """Emergency: close all open MIS positions at market price."""
    try:
        positions = kite.positions()["net"]
        for pos in positions:
            if pos["product"] == "MIS" and pos["quantity"] != 0:
                side = "SELL" if pos["quantity"] > 0 else "BUY"
                qty = abs(pos["quantity"])
                place_order(kite, pos["tradingsymbol"], side, qty, "MARKET", tag="SQUAREOFF")
                print(f"  Squared off {pos['tradingsymbol']} {qty} shares")
    except Exception as e:
        logger.log_error(f"Square off failed: {e}")
