from decimal import Decimal
from typing import List, Dict, Any, Optional
from app.schemas.risk import RiskLimits, PortfolioRisk
from app.models.order import Order, TransactionType
from app.schemas.market import Tick
import structlog

logger = structlog.get_logger()

class RiskManager:
    def __init__(self, limits: RiskLimits):
        self.limits = limits
        self.current_risk = PortfolioRisk()
        # symbol -> quantity (positive for long, negative for short)
        self.positions: Dict[str, Decimal] = {}
        # symbol -> ltp
        self.last_prices: Dict[str, Decimal] = {}
        # symbol -> entry_price
        self.entry_prices: Dict[str, Decimal] = {}

    def update_position(self, symbol: str, quantity: Decimal, price: Decimal):
        """Update position on order fill."""
        if symbol not in self.positions:
            self.positions[symbol] = Decimal("0")
            self.entry_prices[symbol] = price
        
        self.positions[symbol] += quantity
        self.last_prices[symbol] = price
        
        if self.positions[symbol] == 0:
            self.positions.pop(symbol)
            self.entry_prices.pop(symbol)
            
        self._recalculate_risk()

    def update_market_price(self, tick: Tick):
        """Update MTM P&L on every tick."""
        if tick.symbol in self.positions:
            self.last_prices[tick.symbol] = tick.ltp
            self._recalculate_risk()

    def _recalculate_risk(self):
        net_pnl = Decimal("0")
        total_exposure = Decimal("0")
        concentration: Dict[str, float] = {}
        
        for symbol, qty in self.positions.items():
            ltp = self.last_prices.get(symbol, Decimal("0"))
            entry = self.entry_prices.get(symbol, ltp)
            
            # Unrealized P&L
            net_pnl += (ltp - entry) * qty
            total_exposure += abs(qty * ltp)
        
        self.current_risk.net_pnl = net_pnl
        self.current_risk.total_exposure = total_exposure
        self.current_risk.open_positions_count = len(self.positions)
        
        if total_exposure > 0:
            for symbol, qty in self.positions.items():
                ltp = self.last_prices.get(symbol, Decimal("0"))
                concentration[symbol] = float((abs(qty * ltp) / total_exposure) * 100)
        
        self.current_risk.concentration_risk_pct = concentration
        self._check_limits()

    def _check_limits(self):
        breaches = []
        
        # 1. Daily Loss Limit
        if self.current_risk.net_pnl <= -self.limits.max_portfolio_loss_per_day:
            breaches.append("MAX_DAILY_LOSS_BREACHED")
            
        # 2. Max Open Positions
        if self.current_risk.open_positions_count > self.limits.max_open_positions:
            breaches.append("MAX_OPEN_POSITIONS_EXCEEDED")
            
        # 3. Total Exposure / Leverage (Simplified)
        # Assuming capital is 1M for leverage calc in this example
        leverage = float(self.current_risk.total_exposure / Decimal("1000000"))
        if leverage > self.limits.max_leverage:
            breaches.append("MAX_LEVERAGE_EXCEEDED")

        self.current_risk.breached_limits = breaches
        
        if not breaches:
            self.current_risk.risk_level = "GREEN"
        elif len(breaches) == 1:
            self.current_risk.risk_level = "YELLOW"
        elif len(breaches) == 2:
            self.current_risk.risk_level = "ORANGE"
        else:
            self.current_risk.risk_level = "RED"
            
        if self.current_risk.risk_level in ["ORANGE", "RED"]:
            logger.error("RISK LIMIT BREACHED", 
                         level=self.current_risk.risk_level, 
                         breaches=breaches)

    def validate_order(self, order: Order) -> (bool, Optional[str]):
        """Check if an order is allowed under current risk limits."""
        # Check blacklist
        if order.symbol in self.limits.instruments_blacklist:
            return False, "INSTRUMENT_BLACKLISTED"
            
        # Check hard limits
        if self.current_risk.risk_level == "RED":
            return False, "KILL_SWITCH_ACTIVE"
            
        # Check position size limit
        order_value = order.quantity * (order.price or self.last_prices.get(order.symbol, Decimal("0")))
        if order_value > self.limits.max_position_size:
            return False, "MAX_POSITION_SIZE_EXCEEDED"
            
        return True, None
