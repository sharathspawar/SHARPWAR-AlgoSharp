from abc import ABC, abstractmethod
from typing import Optional, Dict, Any
from app.schemas.market import Tick, OHLCV
from app.schemas.strategy import Signal
from app.models.order import Order

class StrategyBase(ABC):
    def __init__(self, strategy_id: str, config: Dict[str, Any]):
        self.strategy_id = strategy_id
        self.config = config
        self.active = False

    @abstractmethod
    async def on_tick(self, tick: Tick) -> Optional[Signal]:
        """Process real-time tick and optionally return a signal."""
        pass

    @abstractmethod
    async def on_candle(self, candle: OHLCV) -> Optional[Signal]:
        """Process formed candle and optionally return a signal."""
        pass

    @abstractmethod
    async def on_order_update(self, order: Order) -> None:
        """Handle status updates for orders placed by this strategy."""
        pass

    @abstractmethod
    def get_state(self) -> dict:
        """Return the current internal state for persistence or UI."""
        pass

    @abstractmethod
    def reset(self) -> None:
        """Reset internal indicators and state."""
        pass

    def start(self):
        self.active = True

    def stop(self):
        self.active = False
