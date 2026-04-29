import json
import asyncio
import websockets
import structlog
from typing import List, Callable, Awaitable, Optional
from datetime import datetime
from decimal import Decimal
from app.schemas.market import Tick
from app.services.data_ingestion.base import DataSource

logger = structlog.get_logger()

class TrueDataDataSource(DataSource):
    def __init__(self, username: str, password: str, url: str = "wss://truedata.io/ws"):
        self.username = username
        self.password = password
        self.url = url
        self.ws: Optional[websockets.WebSocketClientProtocol] = None
        self.callback: Optional[Callable[[Tick], Awaitable[None]]] = None
        self._connected = False
        self.subscriptions = set()

    async def connect(self):
        try:
            self.ws = await websockets.connect(self.url)
            # Authenticate
            auth_msg = {
                "method": "auth",
                "params": {"username": self.username, "password": self.password}
            }
            await self.ws.send(json.dumps(auth_msg))
            resp = await self.ws.recv()
            data = json.loads(resp)
            if data.get("status") == "success":
                self._connected = True
                logger.info("Connected to TrueData WebSocket", source="TrueData")
                asyncio.create_task(self._listen())
            else:
                logger.error("Authentication failed for TrueData", source="TrueData")
        except Exception as e:
            logger.error("Failed to connect to TrueData", error=str(e))

    async def _listen(self):
        try:
            async for message in self.ws:
                data = json.loads(message)
                if data.get("type") == "tick":
                    tick = self._normalize_tick(data)
                    if self.callback:
                        await self.callback(tick)
        except Exception as e:
            logger.error("Error in TrueData listener", error=str(e))
            self._connected = False

    def _normalize_tick(self, data: dict) -> Tick:
        # Map TrueData specific fields to unified Tick model
        return Tick(
            symbol=data["symbol"],
            exchange=data["exchange"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            ltp=Decimal(str(data["ltp"])),
            open=Decimal(str(data["open"])),
            high=Decimal(str(data["high"])),
            low=Decimal(str(data["low"])),
            close=Decimal(str(data["close"])),
            volume=data["volume"],
            bid=Decimal(str(data.get("bid", 0))),
            ask=Decimal(str(data.get("ask", 0))),
            bid_qty=data.get("bid_qty", 0),
            ask_qty=data.get("ask_qty", 0),
            oi=data.get("oi", 0),
            iv=data.get("iv", 0.0),
            greeks=data.get("greeks", {})
        )

    async def disconnect(self):
        if self.ws:
            await self.ws.close()
        self._connected = False

    async def subscribe(self, symbols: List[str]):
        if self._connected:
            sub_msg = {"method": "subscribe", "params": {"symbols": symbols}}
            await self.ws.send(json.dumps(sub_msg))
            self.subscriptions.update(symbols)

    async def unsubscribe(self, symbols: List[str]):
        if self._connected:
            unsub_msg = {"method": "unsubscribe", "params": {"symbols": symbols}}
            await self.ws.send(json.dumps(unsub_msg))
            self.subscriptions.difference_update(symbols)

    def set_callback(self, callback: Callable[[Tick], Awaitable[None]]):
        self.callback = callback

    @property
    def is_connected(self) -> bool:
        return self._connected
