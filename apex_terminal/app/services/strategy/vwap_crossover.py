from typing import Optional, Dict, Any
from decimal import Decimal
from datetime import datetime
from app.schemas.market import Tick, OHLCV
from app.schemas.strategy import Signal
from app.services.strategy.base import StrategyBase
from app.models.order import Order
import structlog

logger = structlog.get_logger()

class VWAPCrossover(StrategyBase):
    def __init__(self, strategy_id: str, config: Dict[str, Any]):
        super().__init__(strategy_id, config)
        self.symbol = config.get("symbol")
        self.quantity = config.get("quantity", 1)
        self.reset()

    def reset(self):
        self.cum_vol = Decimal("0")
        self.cum_pv = Decimal("0")
        self.vwap = Decimal("0")
        self.last_price = Decimal("0")
        self.position = 0 # 0: flat, 1: long, -1: short
        self.current_day = None

    async def on_tick(self, tick: Tick) -> Optional[Signal]:
        if not self.active or tick.symbol != self.symbol:
            return None

        # Reset VWAP on new day
        tick_day = tick.timestamp.date()
        if self.current_day != tick_day:
            self.reset()
            self.current_day = tick_day

        # Update VWAP
        # Note: In production, we'd use true intraday cumulative data
        # Here we approximate based on ticks arriving
        self.cum_vol += Decimal(str(tick.volume))
        self.cum_pv += tick.ltp * Decimal(str(tick.volume))
        
        if self.cum_vol > 0:
            self.vwap = self.cum_pv / self.cum_vol

        signal = None
        
        # Strategy Logic:
        # Buy if price crosses ABOVE VWAP
        if self.last_price <= self.vwap < tick.ltp and self.position <= 0:
            signal = Signal(
                strategy_id=self.strategy_id,
                symbol=self.symbol,
                action="BUY",
                quantity=self.quantity,
                confidence=0.8,
                reason=f"Price {tick.ltp} crossed above VWAP {self.vwap.quantize(Decimal('0.01'))}",
                timestamp=tick.timestamp
            )
            self.position = 1
            
        # Sell if price crosses BELOW VWAP
        elif self.last_price >= self.vwap > tick.ltp and self.position >= 0:
            signal = Signal(
                strategy_id=self.strategy_id,
                symbol=self.symbol,
                action="SELL",
                quantity=self.quantity,
                confidence=0.8,
                reason=f"Price {tick.ltp} crossed below VWAP {self.vwap.quantize(Decimal('0.01'))}",
                timestamp=tick.timestamp
            )
            self.position = -1

        self.last_price = tick.ltp
        return signal

    async def on_candle(self, candle: OHLCV) -> Optional[Signal]:
        # VWAP is usually computed on ticks, but can be updated on candles
        return None

    async def on_order_update(self, order: Order) -> None:
        logger.info("VWAP strategy received order update", 
                    strategy_id=self.strategy_id, 
                    status=order.status)

    def get_state(self) -> dict:
        return {
            "strategy_id": self.strategy_id,
            "symbol": self.symbol,
            "vwap": float(self.vwap),
            "last_price": float(self.last_price),
            "position": self.position
        }
