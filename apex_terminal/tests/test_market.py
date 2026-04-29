import pytest
from httpx import AsyncClient
from datetime import datetime
from decimal import Decimal
from app.models.market import OHLCV
from app.schemas.market import Tick
import json
import redis.asyncio as redis
from app.core.config import settings

@pytest.mark.asyncio
async def test_get_quote(async_client: AsyncClient):
    # Setup: Put a mock tick in Redis
    r = redis.from_url(settings.REDIS_URL)
    tick_data = {
        "symbol": "RELIANCE.NSE",
        "exchange": "NSE",
        "timestamp": "2026-04-29T10:00:00",
        "ltp": 2500.50,
        "open": 2500.00,
        "high": 2505.00,
        "low": 2498.00,
        "close": 2500.00,
        "volume": 100000
    }
    await r.set("last_tick:RELIANCE.NSE", json.dumps(tick_data))
    await r.close()

    response = await async_client.get("/api/v1/market/quote?symbol=RELIANCE.NSE")
    assert response.status_code == 200
    data = response.json()
    assert data["symbol"] == "RELIANCE.NSE"
    assert data["ltp"] == 2500.50

@pytest.mark.asyncio
async def test_get_ohlcv(async_client: AsyncClient, db_session):
    # Setup: Insert some OHLCV data into DB
    ohlcv = OHLCV(
        symbol="RELIANCE.NSE",
        timestamp=datetime.utcnow(),
        open=Decimal("2500.00"),
        high=Decimal("2510.00"),
        low=Decimal("2490.00"),
        close=Decimal("2505.00"),
        volume=50000
    )
    db_session.add(ohlcv)
    await db_session.commit()

    response = await async_client.get("/api/v1/market/ohlcv?symbol=RELIANCE.NSE&interval=1m&bars=10")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    assert data[0]["symbol"] == "RELIANCE.NSE"
    assert float(data[0]["close"]) == 2505.00

@pytest.mark.asyncio
async def test_search_symbols(async_client: AsyncClient):
    response = await async_client.get("/api/v1/market/search?q=reli")
    assert response.status_code == 200
    data = response.json()
    assert "RELIANCE.NSE" in data
