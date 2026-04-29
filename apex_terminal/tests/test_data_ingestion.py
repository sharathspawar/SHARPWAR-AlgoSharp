import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime
from decimal import Decimal
from app.schemas.market import Tick
from app.services.data_ingestion.manager import DataFeedManager
from app.services.data_ingestion.mock_source import MockDataSource

@pytest.mark.asyncio
async def test_data_feed_manager_deduplication():
    # Setup manager with a mock redis
    manager = DataFeedManager("redis://localhost:6379/0")
    manager.redis = AsyncMock()
    
    tick = Tick(
        symbol="RELIANCE.NSE",
        exchange="NSE",
        timestamp=datetime(2026, 4, 29, 10, 0, 0),
        ltp=Decimal("2500.00"),
        open=Decimal("2500.00"),
        high=Decimal("2500.00"),
        low=Decimal("2500.00"),
        close=Decimal("2500.00"),
        volume=1000
    )
    
    # First tick
    await manager.on_new_tick(tick)
    assert manager.redis.publish.call_count == 1
    
    # Duplicate tick (same timestamp)
    await manager.on_new_tick(tick)
    assert manager.redis.publish.call_count == 1
    
    # Newer tick
    tick_new = tick.model_copy()
    tick_new.timestamp = datetime(2026, 4, 29, 10, 0, 1)
    await manager.on_new_tick(tick_new)
    assert manager.redis.publish.call_count == 2

@pytest.mark.asyncio
async def test_mock_data_source_flow():
    source = MockDataSource()
    manager = DataFeedManager("redis://localhost:6379/0")
    manager.redis = AsyncMock()
    manager.add_source(source)
    
    await source.connect()
    await source.subscribe(["SBIN.NSE"])
    
    # Wait for a few ticks
    await asyncio.sleep(2.5)
    
    assert manager.redis.publish.call_count >= 2
    await source.disconnect()
