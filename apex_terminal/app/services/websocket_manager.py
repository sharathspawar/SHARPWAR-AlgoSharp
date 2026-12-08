import time
import asyncio
import json
from typing import Dict, Set, Optional
from fastapi import WebSocket
import structlog
from app.core.config import settings

logger = structlog.get_logger()

class ConnectionManager:
    def __init__(self):
        # {client_id: WebSocket}
        self.active_connections: Dict[str, WebSocket] = {}
        
    async def connect(self, client_id: str, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[client_id] = websocket
        logger.info("New client connected", client_id=client_id)
        
        # Immediately send current state to the new client
        from app.core.dev_state import dev_state
        await self._safe_send(websocket, json.dumps({
            "type": "PORTFOLIO",
            "payload": {
                "equity": dev_state.equity,
                "daily_pnl": dev_state.daily_pnl,
                "positions": dev_state.positions,
                "holdings": dev_state.holdings
            }
        }), client_id)

    async def disconnect(self, client_id: str):
        self.active_connections.pop(client_id, None)
        logger.info("Client disconnected", client_id=client_id)

    async def broadcast_to_all(self, message: dict):
        """Send a message to all connected clients."""
        if not self.active_connections:
            return
            
        msg_payload = json.dumps(message)
        tasks = []
        for client_id, ws in list(self.active_connections.items()):
            tasks.append(self._safe_send(ws, msg_payload, client_id))
        
        if tasks:
            await asyncio.gather(*tasks)

    async def broadcast_tick(self, symbol: str, price: float, change_pct: float):
        """Broadcast price update to all clients."""
        await self.broadcast_to_all({
            "type": "TICK",
            "symbol": symbol,
            "price": price,
            "change_pct": change_pct,
            "time": time.time(),  # Unix seconds (was the event loop's monotonic clock)
        })

    async def broadcast_portfolio(self, equity: float, daily_pnl: float, positions: list, holdings: list = None):
        """Broadcast portfolio update to all clients."""
        await self.broadcast_to_all({
            "type": "PORTFOLIO",
            "payload": {
                "equity": equity,
                "daily_pnl": daily_pnl,
                "positions": positions,
                "holdings": holdings or []
            }
        })

    async def broadcast_trade_event(self, event: dict):
        """Broadcast a trade event (BUY/SELL) to all clients."""
        await self.broadcast_to_all({
            "type": "TRADE_EVENT",
            "payload": event
        })

    async def start_redis_listener(self):
        """No-op in DEV_MODE."""
        logger.info("DEV_MODE: Redis listener skipped")
        while True:
            await asyncio.sleep(3600)

    async def _safe_send(self, ws: WebSocket, message: str, client_id: str):
        try:
            await ws.send_text(message)
        except Exception:
            # Client might have disconnected abruptly
            await self.disconnect(client_id)

# Global manager instance
ws_manager = ConnectionManager()
