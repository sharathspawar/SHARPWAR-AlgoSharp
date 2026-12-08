import asyncio
from typing import Optional, Dict, Any
from kiteconnect import KiteConnect
from app.models.order import Order, OrderStatus, TransactionType, OrderType
from app.services.oms.base import BaseBrokerConnector
from app.core.config import settings
import structlog

logger = structlog.get_logger()

class ZerodhaConnector(BaseBrokerConnector):
    def __init__(self, api_key: str, access_token: str):
        self.kite = KiteConnect(api_key=api_key)
        self.kite.set_access_token(access_token)
        self.loop = asyncio.get_event_loop()

    async def _run_sync(self, func, *args, **kwargs):
        """Helper to run synchronous Kite calls in a separate thread."""
        return await self.loop.run_in_executor(None, lambda: func(*args, **kwargs))

    async def place_order(self, order: Order) -> str:
        """
        Place an order via Kite Connect API.
        Maps internal Order model to Kite parameters.
        """
        try:
            # Map transaction type
            variety = self.kite.VARIETY_REGULAR
            exchange = order.exchange
            tradingsymbol = order.symbol
            transaction_type = self.kite.TRANSACTION_TYPE_BUY if order.transaction_type == TransactionType.BUY else self.kite.TRANSACTION_TYPE_SELL
            quantity = int(order.quantity)
            product = self.kite.PRODUCT_MIS # Defaulting to MIS for intraday as per spec context
            order_type = self.kite.ORDER_TYPE_MARKET if order.order_type == OrderType.MARKET else self.kite.ORDER_TYPE_LIMIT
            price = float(order.price) if order.price else None
            
            order_id = await self._run_sync(
                self.kite.place_order,
                variety=variety,
                exchange=exchange,
                tradingsymbol=tradingsymbol,
                transaction_type=transaction_type,
                quantity=quantity,
                product=product,
                order_type=order_type,
                price=price,
                tag=order.tag,
                # SEBI retail-algo rules (from 1 Apr 2026): Kite rejects MARKET orders without it.
                market_protection=-1 if order_type == self.kite.ORDER_TYPE_MARKET else None,
            )
            
            logger.info("Zerodha order placed", 
                        symbol=order.symbol, 
                        broker_id=order_id, 
                        client_id=order.client_order_id)
            return order_id
            
        except Exception as e:
            logger.error("Zerodha placement failed", error=str(e), symbol=order.symbol)
            raise

    async def cancel_order(self, broker_order_id: str) -> bool:
        try:
            await self._run_sync(
                self.kite.cancel_order,
                variety=self.kite.VARIETY_REGULAR,
                order_id=broker_order_id
            )
            return True
        except Exception as e:
            logger.error("Zerodha cancel failed", error=str(e), order_id=broker_order_id)
            return False

    async def modify_order(self, broker_order_id: str, **kwargs) -> bool:
        try:
            await self._run_sync(
                self.kite.modify_order,
                variety=self.kite.VARIETY_REGULAR,
                order_id=broker_order_id,
                **kwargs
            )
            return True
        except Exception as e:
            logger.error("Zerodha modify failed", error=str(e), order_id=broker_order_id)
            return False

    async def get_order_status(self, broker_order_id: str) -> dict:
        """Fetch order details and normalize to internal format."""
        try:
            order_history = await self._run_sync(self.kite.order_history, order_id=broker_order_id)
            if not order_history:
                return {"status": "UNKNOWN"}
            
            latest = order_history[-1]
            return {
                "status": self._map_status(latest["status"]),
                "filled_quantity": float(latest["filled_quantity"]),
                "average_price": float(latest["average_price"]),
                "broker_order_id": broker_order_id
            }
        except Exception as e:
            logger.error("Zerodha status fetch failed", error=str(e), order_id=broker_order_id)
            return {"status": "ERROR"}

    def _map_status(self, kite_status: str) -> str:
        mapping = {
            "COMPLETE": "FILLED",
            "REJECTED": "REJECTED",
            "CANCELLED": "CANCELLED",
            "OPEN": "OPEN",
            "UPDATE": "OPEN",
            "TRIGGER PENDING": "OPEN"
        }
        return mapping.get(kite_status, "OPEN")
