from abc import ABC, abstractmethod
from typing import List, Optional
from app.models.order import Order

class BaseBrokerConnector(ABC):
    @abstractmethod
    async def place_order(self, order: Order) -> str:
        """Place an order with the broker and return broker_order_id."""
        pass

    @abstractmethod
    async def cancel_order(self, broker_order_id: str) -> bool:
        """Cancel an existing order."""
        pass

    @abstractmethod
    async def modify_order(self, broker_order_id: str, **kwargs) -> bool:
        """Modify an existing order."""
        pass

    @abstractmethod
    async def get_order_status(self, broker_order_id: str) -> dict:
        """Fetch current status of an order from the broker."""
        pass
