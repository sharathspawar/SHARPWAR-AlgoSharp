import asyncio
import random
from datetime import datetime
from decimal import Decimal
from typing import List, Callable, Awaitable, Optional
from app.schemas.market import Tick
from app.services.data_ingestion.base import DataSource

class MockDataSource(DataSource):
    def __init__(self):
        self.callback: Optional[Callable[[Tick], Awaitable[None]]] = None
        self._connected = False
        self.subscriptions = set()
        self._task = None

    async def connect(self):
        self._connected = True
        self._task = asyncio.create_task(self._generate_data())

    async def disconnect(self):
        self._connected = False
        if self._task:
            self._task.cancel()

    async def subscribe(self, symbols: List[str]):
        self.subscriptions.update(symbols)

    async def unsubscribe(self, symbols: List[str]):
        self.subscriptions.difference_update(symbols)

    def set_callback(self, callback: Callable[[Tick], Awaitable[None]]):
        self.callback = callback

    @property
    def is_connected(self) -> bool:
        return self._connected

    async def _generate_data(self):
        prices = {}
        while self._connected:
            if not self.subscriptions:
                await asyncio.sleep(1)
                continue

            for symbol in list(self.subscriptions):
                if symbol not in prices:
                    prices[symbol] = Decimal(random.uniform(100, 2000))
                
                # Random walk
                prices[symbol] *= Decimal(1 + random.uniform(-0.001, 0.001))
                
                tick = Tick(
                    symbol=symbol,
                    exchange="NSE",
                    timestamp=datetime.utcnow(),
                    ltp=prices[symbol].quantize(Decimal("0.01")),
                    open=prices[symbol],
                    high=prices[symbol],
                    low=prices[symbol],
                    close=prices[symbol],
                    volume=random.randint(100, 10000)
                )
                
                if self.callback:
                    await self.callback(tick)
            
            await asyncio.sleep(1) # 1 second frequency as per spec
