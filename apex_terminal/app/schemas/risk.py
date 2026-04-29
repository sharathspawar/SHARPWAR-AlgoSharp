from pydantic import BaseModel
from decimal import Decimal
from typing import List, Dict, Optional

class RiskLimits(BaseModel):
    max_portfolio_loss_per_day: Decimal
    max_position_size: Decimal
    max_leverage: float
    max_open_positions: int
    max_loss_per_trade: Decimal
    instruments_blacklist: List[str] = []

class PortfolioRisk(BaseModel):
    net_pnl: Decimal = Decimal("0")
    total_exposure: Decimal = Decimal("0")
    open_positions_count: int = 0
    concentration_risk_pct: Dict[str, float] = {}
    breached_limits: List[str] = []
    risk_level: str = "GREEN" # GREEN, YELLOW (WARNING), ORANGE (SOFT), RED (HARD)
