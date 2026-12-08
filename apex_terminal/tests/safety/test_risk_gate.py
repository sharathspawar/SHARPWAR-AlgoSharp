from decimal import Decimal
from datetime import datetime

import pytest

from app.core.dev_state import dev_state
from app.models.order import Order, TransactionType
from app.schemas.market import Tick
from app.schemas.risk import RiskLimits
from app.services.risk.manager import RiskManager


def manager():
    rm = RiskManager(RiskLimits(
        max_portfolio_loss_per_day=Decimal("1000"), max_position_size=Decimal("100000"),
        max_leverage=5.0, max_open_positions=5, max_loss_per_trade=Decimal("500"),
    ))
    rm.update_position("SBIN", Decimal("100"), Decimal("500"))
    return rm


def drop(rm, price):
    rm.update_market_price(Tick(symbol="SBIN", exchange="NSE", timestamp=datetime.utcnow(),
                                ltp=Decimal(price), open=500, high=500, low=price, close=price, volume=1))


def order(symbol, side, qty, price=500):
    return Order(symbol=symbol, transaction_type=TransactionType[side], quantity=qty, price=Decimal(str(price)))


def test_orange_blocks_new_entries():
    rm = manager()
    drop(rm, 480)  # -2000 on a 1000 daily limit
    assert rm.current_risk.risk_level == "ORANGE"
    ok, reason = rm.validate_order(order("INFY", "BUY", 1))
    assert not ok and reason.startswith("DAILY_LOSS_LIMIT")
    # adding to the losing position is an entry too
    assert not rm.validate_order(order("SBIN", "BUY", 10))[0]


@pytest.mark.parametrize("qty", [100, 40])
def test_orange_allows_exits(qty):
    rm = manager()
    drop(rm, 480)
    assert rm.validate_order(order("SBIN", "SELL", qty)) == (True, None)


def test_flip_is_not_an_exit():
    rm = manager()
    drop(rm, 480)
    assert not rm.validate_order(order("SBIN", "SELL", 150))[0]


def test_red_allows_exits():
    rm = manager()
    rm.current_risk.risk_level = "RED"
    assert rm.validate_order(order("SBIN", "SELL", 100))[0]
    assert not rm.validate_order(order("INFY", "BUY", 1))[0]


def test_consecutive_losses_do_not_block_exits():
    rm = manager()
    rm.consecutive_losses = 5
    assert rm.validate_order(order("SBIN", "SELL", 100))[0]


def test_halt_blocks_entries_allows_exits():
    rm = manager()
    dev_state.trading_halted = True
    dev_state.halt_reason = "manual kill switch"
    ok, reason = rm.validate_order(order("INFY", "BUY", 1))
    assert not ok and "TRADING_HALTED" in reason
    assert rm.validate_order(order("SBIN", "SELL", 100))[0]
