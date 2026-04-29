import json
import asyncio
from typing import List, Callable, Awaitable, Optional
from datetime import datetime
from decimal import Decimal
from NorenRestApiPy.NorenApi import NorenApi
from app.schemas.market import Tick
from app.services.data_ingestion.base import DataSource
import structlog

logger = structlog.get_logger()

class ShoonyaDataSource(DataSource):
    def __init__(self, api_instance: NorenApi):
        # We assume the api_instance is already authenticated
        self.api = api_instance
        self.callback: Optional[Callable[[Tick], Awaitable[None]]] = None
        self._connected = False
        self.subscriptions = set()

    async def connect(self):
        # Shoonya WebSocket connection logic
        # The NorenApi uses a callback-based websocket
        def event_handler(msg):
            asyncio.create_task(self._handle_message(msg))

        self.api.start_websocket(subscribe_callback=event_handler)
        self._connected = True
        logger.info("Shoonya WebSocket started")

    async def _handle_message(self, msg: dict):
        if msg.get("t") == "tk": # Tick message
            tick = self._normalize_tick(msg)
            if self.callback:
                await self.callback(tick)

    def _normalize_tick(self, data: dict) -> Tick:
        # Shoonya (Noren) tick format mapping
        # lp: LTP, v: Volume, ts: Trading Symbol
        return Tick(
            symbol=data.get("tk"), # Using token or symbol depending on sub
            exchange=data.get("e", "NSE"),
            timestamp=datetime.now(), # Shoonya doesn't always send full TS in ticks
            ltp=Decimal(data.get("lp", "0")),
            open=Decimal(data.get("o", "0")),
            high=Decimal(data.get("h", "0")),
            low=Decimal(data.get("l", "0")),
            close=Decimal(data.get("c", "0")),
            volume=int(data.get("v", 0))
        )

    async def disconnect(self):
        self.api.close_websocket()
        self._connected = False

    async def subscribe(self, symbols: List[str]):
        # Shoonya requires exchange:token for subscription
        for sym in symbols:
            self.api.subscribe(sym) # Assumes sym is in 'NSE|22' format
        self.subscriptions.update(symbols)

    async def unsubscribe(self, symbols: List[str]):
        for sym in symbols:
            self.api.unsubscribe(sym)
        self.subscriptions.difference_update(symbols)

    def set_callback(self, callback: Callable[[Tick], Awaitable[None]]):
        self.callback = callback

    @property
    def is_connected(self) -> bool:
        return self._connected
        # Ideally check self.api.websocket_connected if available in SDK
