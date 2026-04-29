from pydantic import BaseModel, Field
from datetime import datetime
from decimal import Decimal
from typing import Optional, Dict

class Tick(BaseModel):
    symbol: str = Field(..., description="RELIANCE.NSE or AAPL.NASDAQ")
    exchange: str
    timestamp: datetime
    ltp: Decimal = Field(..., description="Last traded price")
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int
    bid: Optional[Decimal] = None
    ask: Optional[Decimal] = None
    bid_qty: Optional[int] = None
    ask_qty: Optional[int] = None
    oi: Optional[int] = None # Open interest (F&O only)
    iv: Optional[float] = None # Implied volatility (options only)
    greeks: Optional[Dict[str, float]] = None # Delta, Gamma, Theta, Vega (options only)

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            Decimal: lambda v: float(v)
        }

class OHLCV(BaseModel):
    symbol: str
    timestamp: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int
    oi: Optional[int] = None
