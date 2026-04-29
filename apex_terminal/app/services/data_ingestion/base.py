from abc import ABC, abstractmethod
from typing import List, Callable, Awaitable
from app.schemas.market import Tick

class DataSource(ABC):
    @abstractmethod
    async def connect(self):
        """Establish connection to the data source."""
        pass

    @abstractmethod
    async def disconnect(self):
        """Close connection to the data source."""
        pass

    @abstractmethod
    async def subscribe(self, symbols: List[str]):
        """Subscribe to specific symbols."""
        pass

    @abstractmethod
    async def unsubscribe(self, symbols: List[str]):
        """Unsubscribe from specific symbols."""
        pass

    @abstractmethod
    def set_callback(self, callback: Callable[[Tick], Awaitable[None]]):
        """Set a callback function for when new data arrives."""
        pass

    @property
    @abstractmethod
    def is_connected(self) -> bool:
        """Return True if connected to the source."""
        pass
