import json
from typing import List, Optional
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
import redis.asyncio as redis
from app.models.market import OHLCV
from app.schemas.market import Tick, OHLCV as OHLCVSchema
from app.core.config import settings
import structlog

logger = structlog.get_logger()

class MarketDataService:
    def __init__(self, db: AsyncSession, redis_url: str):
        self.db = db
        self.redis = redis.from_url(redis_url)

    async def get_quote(self, symbol: str) -> Optional[Tick]:
        """Fetch the latest tick from Redis cache."""
        # Note: In a production environment, we'd also store the latest tick 
        # in a Redis Hash for direct O(1) access instead of just Pub/Sub
        tick_data = await self.redis.get(f"last_tick:{symbol}")
        if tick_data:
            return Tick.model_validate_json(tick_data)
        return None

    async def get_ohlcv(
        self, 
        symbol: str, 
        interval: str = "1m", 
        bars: int = 100
    ) -> List[OHLCVSchema]:
        """Fetch historical OHLCV data from TimescaleDB."""
        # For simplicity, we query the 1m table. 
        # In prod, we'd use continuous aggregates for other intervals.
        query = (
            select(OHLCV)
            .where(OHLCV.symbol == symbol)
            .order_by(desc(OHLCV.timestamp))
            .limit(bars)
        )
        
        result = await self.db.execute(query)
        rows = result.scalars().all()
        
        return [
            OHLCVSchema(
                symbol=row.symbol,
                timestamp=row.timestamp,
                open=row.open,
                high=row.high,
                low=row.low,
                close=row.close,
                volume=row.volume,
                oi=row.oi
            ) for row in reversed(rows)
        ]

    async def search_symbols(self, query: str) -> List[str]:
        """Fuzzy search for symbols (Mock implementation)."""
        # In prod, this would query an 'instruments' table or a search index (Elastic/RedisSearch)
        mock_instruments = ["RELIANCE.NSE", "TCS.NSE", "INFY.NSE", "AAPL.NASDAQ", "TSLA.NASDAQ", "BTC.BINANCE"]
        return [s for s in mock_instruments if query.upper() in s.upper()]
