import uuid
import asyncio
import random
from app.models.order import Order, OrderStatus
from app.services.oms.base import BaseBrokerConnector
import structlog

logger = structlog.get_logger()

class PaperTradeConnector(BaseBrokerConnector):
    async def place_order(self, order: Order) -> str:
        # Simulate network latency
        await asyncio.sleep(random.uniform(0.05, 0.2))
        
        broker_order_id = f"PAPER-{uuid.uuid4().hex[:8]}"
        logger.info("Paper order placed", 
                    symbol=order.symbol, 
                    qty=order.quantity, 
                    broker_id=broker_order_id)
        
        # In a real OMS, we'd start a background task to poll or listen for fills
        # For paper trading, let's simulate a fill after 1 second if it's a MARKET order
        if order.order_type == "MARKET":
            asyncio.create_task(self._simulate_fill(order, broker_order_id))
            
        return broker_order_id

    async def _simulate_fill(self, order: Order, broker_order_id: str):
        await asyncio.sleep(1)
        # In a real app, this would update the DB and notify via WebSocket
        # For now, we just log it. The actual DB update should be in the OMS Manager.
        logger.info("Paper order filled", 
                    symbol=order.symbol, 
                    broker_id=broker_order_id, 
                    price=order.price or 100.0)

    async def cancel_order(self, broker_order_id: str) -> bool:
        await asyncio.sleep(0.05)
        return True

    async def modify_order(self, broker_order_id: str, **kwargs) -> bool:
        await asyncio.sleep(0.05)
        return True

    async def get_order_status(self, broker_order_id: str) -> dict:
        return {"status": "FILLED", "broker_order_id": broker_order_id}
