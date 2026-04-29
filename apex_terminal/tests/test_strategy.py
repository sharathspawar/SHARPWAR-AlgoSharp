import pytest
from decimal import Decimal
from datetime import datetime
from app.schemas.market import Tick
from app.services.strategy.vwap_crossover import VWAPCrossover

@pytest.mark.asyncio
async def test_vwap_crossover_logic():
    strategy = VWAPCrossover("test_vwap", {"symbol": "SBIN", "quantity": 10})
    strategy.start()

    # Initial state
    assert strategy.position == 0
    
    # 1. Price is below VWAP
    # Tick 1: LTP 100, Vol 10 -> VWAP 100
    tick1 = Tick(
        symbol="SBIN", exchange="NSE", timestamp=datetime.utcnow(),
        ltp=Decimal("100"), open=100, high=100, low=100, close=100, volume=10
    )
    await strategy.on_tick(tick1)
    assert strategy.vwap == 100
    assert strategy.position == 0 # Price (100) not > VWAP (100)

    # 2. Price crosses ABOVE VWAP
    # Tick 2: LTP 110, Vol 10 -> New VWAP: (100*10 + 110*10) / 20 = 105
    tick2 = Tick(
        symbol="SBIN", exchange="NSE", timestamp=datetime.utcnow(),
        ltp=Decimal("110"), open=110, high=110, low=110, close=110, volume=10
    )
    signal = await strategy.on_tick(tick2)
    assert strategy.vwap == 105
    assert signal is not None
    assert signal.action == "BUY"
    assert strategy.position == 1

    # 3. Price crosses BELOW VWAP
    # Tick 3: LTP 90, Vol 20 -> New VWAP: (105*20 + 90*20) / 40 = 97.5
    tick3 = Tick(
        symbol="SBIN", exchange="NSE", timestamp=datetime.utcnow(),
        ltp=Decimal("90"), open=90, high=90, low=90, close=90, volume=20
    )
    signal = await strategy.on_tick(tick3)
    assert strategy.vwap == Decimal("97.5")
    assert signal is not None
    assert signal.action == "SELL"
    assert strategy.position == -1
