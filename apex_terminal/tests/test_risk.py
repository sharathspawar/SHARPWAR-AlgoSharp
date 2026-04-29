import pytest
from decimal import Decimal
from datetime import datetime
from app.schemas.risk import RiskLimits
from app.services.risk.manager import RiskManager
from app.schemas.market import Tick
from app.models.order import Order

def test_risk_manager_limit_breaches():
    limits = RiskLimits(
        max_portfolio_loss_per_day=Decimal("1000"),
        max_position_size=Decimal("50000"),
        max_leverage=5.0,
        max_open_positions=2,
        max_loss_per_trade=Decimal("500")
    )
    rm = RiskManager(limits)
    
    # 1. Add positions
    rm.update_position("SBIN", Decimal("100"), Decimal("500")) # Value 50,000
    rm.update_position("RELIANCE", Decimal("10"), Decimal("2500")) # Value 25,000
    
    assert rm.current_risk.open_positions_count == 2
    assert rm.current_risk.risk_level == "GREEN"
    
    # 2. Breach max open positions
    rm.update_position("TCS", Decimal("1"), Decimal("3500"))
    assert rm.current_risk.open_positions_count == 3
    assert "MAX_OPEN_POSITIONS_EXCEEDED" in rm.current_risk.breached_limits
    assert rm.current_risk.risk_level == "YELLOW"
    
    # 3. Simulate a loss via tick update
    # SBIN price drops from 500 to 480 (Loss = 20 * 100 = 2,000)
    tick = Tick(
        symbol="SBIN", exchange="NSE", timestamp=datetime.utcnow(),
        ltp=Decimal("480"), open=500, high=500, low=480, close=480, volume=100
    )
    rm.update_market_price(tick)
    
    assert rm.current_risk.net_pnl <= -1000
    assert "MAX_DAILY_LOSS_BREACHED" in rm.current_risk.breached_limits
    assert rm.current_risk.risk_level == "ORANGE"

def test_order_validation():
    limits = RiskLimits(
        max_portfolio_loss_per_day=Decimal("1000"),
        max_position_size=Decimal("10000"),
        max_leverage=5.0,
        max_open_positions=5,
        max_loss_per_trade=Decimal("500"),
        instruments_blacklist=["YESBANK"]
    )
    rm = RiskManager(limits)
    
    # Blacklisted
    order_blacklisted = Order(symbol="YESBANK", quantity=100, price=Decimal("20"))
    ok, error = rm.validate_order(order_blacklisted)
    assert not ok
    assert error == "INSTRUMENT_BLACKLISTED"
    
    # Too large
    order_large = Order(symbol="RELIANCE", quantity=100, price=Decimal("2500")) # 250,000 > 10,000
    ok, error = rm.validate_order(order_large)
    assert not ok
    assert error == "MAX_POSITION_SIZE_EXCEEDED"
    
    # Valid
    order_ok = Order(symbol="SBIN", quantity=10, price=Decimal("500")) # 5,000 < 10,000
    ok, error = rm.validate_order(order_ok)
    assert ok
