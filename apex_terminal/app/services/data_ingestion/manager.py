import asyncio
import json
import redis.asyncio as redis
from typing import List, Dict, Optional
import structlog
from app.schemas.market import Tick
from app.services.data_ingestion.base import DataSource
from app.core.config import settings

logger = structlog.get_logger()

class DataFeedManager:
    def __init__(self, redis_url: str):
        self.sources: List[DataSource] = []
        self.redis = redis.from_url(redis_url)
        self.active_symbols = set()
        self._last_tick_cache: Dict[str, datetime] = {}

    def add_source(self, source: DataSource):
        source.set_callback(self.on_new_tick)
        self.sources.append(source)

    async def connect_all(self):
        for source in self.sources:
            await source.connect()

    async def subscribe(self, symbols: List[str]):
        self.active_symbols.update(symbols)
        for source in self.sources:
            if source.is_connected:
                await source.subscribe(symbols)

    async def on_new_tick(self, tick: Tick):
        """Handle incoming tick data with deduplication and broadcasting."""
        # Deduplication check based on timestamp
        last_ts = self._last_tick_cache.get(tick.symbol)
        if last_ts and tick.timestamp <= last_ts:
            return

        self._last_tick_cache[tick.symbol] = tick.timestamp

        # 1. Publish to Redis for WebSocket fan-out (Module 2 requirement)
        channel = f"tick:{tick.symbol}"
        tick_json = tick.model_dump_json()
        await self.redis.publish(channel, tick_json)

        # 2. Push to Kafka for persistent storage and further processing
        # (Assuming a Kafka producer service will be implemented or we can add it here)
        # For now, we focus on the Redis Pub/Sub chain
        
        # logger.debug("Tick published", symbol=tick.symbol, ltp=tick.ltp)

    async def check_failover(self):
        """Monitor source health and handle failover logic."""
        while True:
            for source in self.sources:
                if not source.is_connected:
                    logger.warning("Data source disconnected, attempting reconnect", source=type(source).__name__)
                    await source.connect()
                    if source.is_connected:
                        await source.subscribe(list(self.active_symbols))
            await asyncio.sleep(5)

    async def start(self):
        await self.connect_all()
        asyncio.create_task(self.check_failover())
