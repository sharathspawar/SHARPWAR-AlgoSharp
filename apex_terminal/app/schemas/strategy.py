from pydantic import BaseModel, Field
from datetime import datetime
from decimal import Decimal
from typing import Optional, Literal

class Signal(BaseModel):
    strategy_id: str
    symbol: str
    action: Literal["BUY", "SELL", "EXIT_LONG", "EXIT_SHORT", "HOLD"]
    order_type: Literal["MARKET", "LIMIT", "SL"] = "MARKET"
    price: Optional[Decimal] = None
    sl_price: Optional[Decimal] = None
    target_price: Optional[Decimal] = None
    quantity: int
    confidence: float = Field(0.0, ge=0, le=1)
    reason: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
