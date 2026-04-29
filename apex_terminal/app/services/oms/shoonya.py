import asyncio
from typing import Optional, Dict, Any
from NorenRestApiPy.NorenApi import NorenApi
from app.models.order import Order, OrderStatus, TransactionType, OrderType
from app.services.oms.base import BaseBrokerConnector
from app.core.config import settings
import structlog

logger = structlog.get_logger()

class ShoonyaConnector(BaseBrokerConnector):
    def __init__(self, user_id: str, password: str, api_key: str, vendor_code: str, imei: str):
        self.api = NorenApi(host='https://api.shoonya.com/NorenWSTP/', 
                            websocket='wss://api.shoonya.com/NorenWSTP/')
        self.user_id = user_id
        self.password = password
        self.api_key = api_key
        self.vendor_code = vendor_code
        self.imei = imei
        self.loop = asyncio.get_event_loop()
        self._authenticated = False

    async def _run_sync(self, func, *args, **kwargs):
        return await self.loop.run_in_executor(None, lambda: func(*args, **kwargs))

    async def authenticate(self, totp: str):
        """Must be called before any other operation."""
        try:
            res = await self._run_sync(
                self.api.login,
                userid=self.user_id,
                password=self.password,
                twoFA=totp,
                vendor_code=self.vendor_code,
                api_secret=self.api_key,
                imei=self.imei
            )
            if res and res.get("stat") == "Ok":
                self._authenticated = True
                logger.info("Shoonya authenticated successfully", user_id=self.user_id)
                return True
            else:
                logger.error("Shoonya authentication failed", response=res)
                return False
        except Exception as e:
            logger.error("Shoonya auth error", error=str(e))
            return False

    async def place_order(self, order: Order) -> str:
        if not self._authenticated:
            raise Exception("Shoonya not authenticated")

        try:
            # Map parameters
            buy_sell = 'B' if order.transaction_type == TransactionType.BUY else 'S'
            product_type = 'M' # MIS
            ord_type = 'MKT' if order.order_type == OrderType.MARKET else 'LMT'
            price = str(order.price) if order.price else '0'
            
            res = await self._run_sync(
                self.api.place_order,
                buy_sell=buy_sell,
                product_type=product_type,
                exchange=order.exchange,
                tradingsymbol=order.symbol,
                quantity=str(int(order.quantity)),
                price_type=ord_type,
                price=price,
                remarks=order.tag
            )
            
            if res and res.get("stat") == "Ok":
                order_id = res.get("norenordno")
                logger.info("Shoonya order placed", broker_id=order_id, symbol=order.symbol)
                return order_id
            else:
                raise Exception(f"Shoonya placement failed: {res.get('emsg')}")
                
        except Exception as e:
            logger.error("Shoonya placement error", error=str(e))
            raise

    async def cancel_order(self, broker_order_id: str) -> bool:
        try:
            res = await self._run_sync(self.api.cancel_order, norenordno=broker_order_id)
            return res.get("stat") == "Ok"
        except Exception:
            return False

    async def modify_order(self, broker_order_id: str, **kwargs) -> bool:
        # Simplification: Shoonya modify requires many params
        return False

    async def get_order_status(self, broker_order_id: str) -> dict:
        try:
            res = await self._run_sync(self.api.single_order_history, norenordno=broker_order_id)
            if not res or not isinstance(res, list):
                return {"status": "UNKNOWN"}
            
            latest = res[0] # Usually first is latest in this SDK
            return {
                "status": self._map_status(latest.get("status")),
                "filled_quantity": float(latest.get("fillshares", 0)),
                "average_price": float(latest.get("avgprc", 0)),
                "broker_order_id": broker_order_id
            }
        except Exception:
            return {"status": "ERROR"}

    def _map_status(self, status: str) -> str:
        mapping = {
            "COMPLETE": "FILLED",
            "REJECTED": "REJECTED",
            "CANCELED": "CANCELLED",
            "OPEN": "OPEN",
            "TRIGGER_PENDING": "OPEN"
        }
        return mapping.get(status, "OPEN")
