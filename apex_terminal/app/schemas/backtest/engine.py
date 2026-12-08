from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class BacktestRequest(BaseModel):
    strategy: Literal["algosharp_core", "vwap_crossover"] = "algosharp_core"
    symbol: str
    interval: Literal["1m", "3m", "5m", "10m", "15m", "30m", "1h"] = "5m"
    start_date: datetime
    end_date: datetime
    initial_capital: float = Field(100_000, gt=0)
    product: Literal["MIS", "CNC"] = "MIS"
    slippage_bps: float = Field(3.0, ge=0, le=100)
    leverage: float = Field(1.0, gt=0, le=5)
    strategy_config: Dict[str, Any] = {}


class BacktestResult(BaseModel):
    request: BacktestRequest
    data_source: str
    bars: int
    metrics: Dict[str, Any]
    trades: List[Dict[str, Any]] = []
    equity_curve: List[Dict[str, Any]] = []
    rejected_orders: int = 0
    note: Optional[str] = None
