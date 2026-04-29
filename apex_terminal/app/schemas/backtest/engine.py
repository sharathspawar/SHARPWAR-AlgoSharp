from pydantic import BaseModel, Field
from datetime import datetime
from decimal import Decimal
from typing import List, Dict, Any, Optional
from app.schemas.order import OrderSchema

class BacktestRequest(BaseModel):
    strategy_id: str
    symbol: str
    start_date: datetime
    end_date: datetime
    initial_capital: Decimal = Decimal("100000")
    strategy_config: Dict[str, Any] = {}

class BacktestMetrics(BaseModel):
    total_trades: int
    win_rate: float
    profit_factor: float
    max_drawdown: float
    sharpe_ratio: float
    total_pnl: Decimal
    return_pct: float

class BacktestResult(BaseModel):
    request: BacktestRequest
    metrics: BacktestMetrics
    trades: List[OrderSchema] = []
    equity_curve: List[Dict[str, Any]] = []
