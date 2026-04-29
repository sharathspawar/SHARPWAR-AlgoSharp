import asyncio
import json
from typing import Dict, Set, Optional
from fastapi import WebSocket
import redis.asyncio as redis
import structlog
from app.core.config import settings

logger = structlog.get_logger()

class ConnectionManager:
    def __init__(self, redis_url: str):
        # {client_id: WebSocket}
        self.active_connections: Dict[str, WebSocket] = {}
        # {symbol: {client_id}}
        self.subscriptions: Dict[str, Set[str]] = {}
        # {client_id: {symbols}} - for efficient cleanup on disconnect
        self.client_subscriptions: Dict[str, Set[str]] = {}
        
        self.redis_url = redis_url
        self.redis: Optional[redis.Redis] = None
        self.pubsub: Optional[redis.client.PubSub] = None
        self._listening_task: Optional[asyncio.Task] = None

    async def connect(self, client_id: str, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[client_id] = websocket
        self.client_subscriptions[client_id] = set()
        logger.info("New client connected", client_id=client_id)

    async def disconnect(self, client_id: str):
        # Clean up subscriptions
        symbols = self.client_subscriptions.pop(client_id, set())
        for symbol in symbols:
            if symbol in self.subscriptions:
                self.subscriptions[symbol].discard(client_id)
                if not self.subscriptions[symbol]:
                    del self.subscriptions[symbol]
                    if self.pubsub:
                        await self.pubsub.unsubscribe(f"tick:{symbol}")

        self.active_connections.pop(client_id, None)
        logger.info("Client disconnected", client_id=client_id)

    async def subscribe(self, client_id: str, symbols: list[str]):
        if client_id not in self.active_connections:
            return

        for symbol in symbols:
            if symbol not in self.subscriptions:
                self.subscriptions[symbol] = set()
                if self.pubsub:
                    await self.pubsub.subscribe(f"tick:{symbol}")
            
            self.subscriptions[symbol].add(client_id)
            self.client_subscriptions[client_id].add(symbol)
            
        logger.info("Client subscribed", client_id=client_id, symbols=symbols)

    async def unsubscribe(self, client_id: str, symbols: list[str]):
        if client_id not in self.active_connections:
            return

        for symbol in symbols:
            if symbol in self.subscriptions:
                self.subscriptions[symbol].discard(client_id)
                if not self.subscriptions[symbol]:
                    del self.subscriptions[symbol]
                    if self.pubsub:
                        await self.pubsub.unsubscribe(f"tick:{symbol}")
            
            if client_id in self.client_subscriptions:
                self.client_subscriptions[client_id].discard(symbol)
        
        logger.info("Client unsubscribed", client_id=client_id, symbols=symbols)

    async def start_redis_listener(self):
        """Background task to listen to Redis and push to WebSockets."""
        self.redis = redis.from_url(self.redis_url)
        self.pubsub = self.redis.pubsub()
        
        logger.info("Starting Redis listener for WebSocket fan-out")
        
        try:
            while True:
                message = await self.pubsub.get_message(ignore_subscribe_milestones=True)
                if message and message['type'] == 'message':
                    channel = message['channel'].decode('utf-8')
                    # Channel format "tick:SYMBOL"
                    symbol = channel.split(":", 1)[1]
                    data = message['data'].decode('utf-8')
                    
                    # Fan-out to all subscribed clients
                    target_clients = self.subscriptions.get(symbol, set())
                    if target_clients:
                        # Convert to JSON for delivery if it's a "tick"
                        msg_payload = json.dumps({
                            "type": "tick",
                            "symbol": symbol,
                            "data": json.loads(data)
                        })
                        
                        # Parallel delivery
                        tasks = []
                        for client_id in target_clients:
                            ws = self.active_connections.get(client_id)
                            if ws:
                                tasks.append(self._safe_send(ws, msg_payload, client_id))
                        
                        if tasks:
                            await asyncio.gather(*tasks)
                
                await asyncio.sleep(0.001) # Ultra-low latency polling
        except Exception as e:
            logger.error("Error in Redis listener task", error=str(e))
        finally:
            if self.pubsub:
                await self.pubsub.close()
            if self.redis:
                await self.redis.close()

    async def _safe_send(self, ws: WebSocket, message: str, client_id: str):
        try:
            await ws.send_text(message)
        except Exception:
            # Client might have disconnected abruptly
            await self.disconnect(client_id)

# Global manager instance
ws_manager = ConnectionManager(settings.REDIS_URL)
