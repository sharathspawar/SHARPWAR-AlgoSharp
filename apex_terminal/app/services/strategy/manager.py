import asyncio
from typing import List, Dict, Optional
from app.services.strategy.base import StrategyBase
from app.schemas.market import Tick
from app.models.order import Order
from app.services.oms.base import BaseBrokerConnector
import structlog

logger = structlog.get_logger()

class StrategyManager:
    def __init__(self, broker: BaseBrokerConnector):
        self.strategies: Dict[str, StrategyBase] = {}
        self.broker = broker
        # Map symbol to list of strategies watching it
        self.symbol_map: Dict[str, List[str]] = {}

    def add_strategy(self, strategy: StrategyBase):
        self.strategies[strategy.strategy_id] = strategy
        symbol = strategy.config.get("symbol")
        if symbol:
            if symbol not in self.symbol_map:
                self.symbol_map[symbol] = []
            self.symbol_map[symbol].append(strategy.strategy_id)
        logger.info("Strategy added", strategy_id=strategy.strategy_id)

    async def on_tick(self, tick: Tick):
        strategy_ids = self.symbol_map.get(tick.symbol, [])
        for sid in strategy_ids:
            strategy = self.strategies.get(sid)
            if strategy and strategy.active:
                signal = await strategy.on_tick(tick)
                if signal:
                    await self._process_signal(signal)

    async def _process_signal(self, signal):
        logger.info("Strategy generated signal", 
                    strategy_id=signal.strategy_id, 
                    action=signal.action)
        
        # In a real system, this would go through the OMS Manager
        # which would handle DB persistence, risk checks, etc.
        # For this scaffold, we directly use the broker.
        
        # Mapping Signal to Order (Partial)
        # Note: In Step 9/10 we'll add full risk management here
        pass

    def start_strategy(self, strategy_id: str):
        if strategy_id in self.strategies:
            self.strategies[strategy_id].start()
            logger.info("Strategy started", strategy_id=strategy_id)

    def stop_strategy(self, strategy_id: str):
        if strategy_id in self.strategies:
            self.strategies[strategy_id].stop()
            logger.info("Strategy stopped", strategy_id=strategy_id)
