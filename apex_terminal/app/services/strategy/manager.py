import asyncio
from decimal import Decimal
from typing import Dict, List, Optional

from app.services.strategy.base import StrategyBase
from app.schemas.market import Tick
from app.schemas.strategy import Signal
from app.models.order import Order, TransactionType, OrderType, OrderStatus
from app.services.oms.base import BaseBrokerConnector
from app.services.risk.manager import RiskManager
import structlog

logger = structlog.get_logger()


class StrategyManager:
    def __init__(self, broker: BaseBrokerConnector, risk_manager: RiskManager):
        self.broker:      BaseBrokerConnector          = broker
        self.risk:        RiskManager                  = risk_manager
        self.strategies:  Dict[str, StrategyBase]      = {}
        self.symbol_map:  Dict[str, List[str]]         = {}  # symbol → [strategy_ids]

    # ── Registration ──────────────────────────────────────────────────────

    def add_strategy(self, strategy: StrategyBase) -> None:
        self.strategies[strategy.strategy_id] = strategy
        symbol = strategy.config.get("symbol")
        if symbol:
            self.symbol_map.setdefault(symbol, []).append(strategy.strategy_id)
        logger.info("Strategy registered", strategy_id=strategy.strategy_id, symbol=symbol)

    def start_strategy(self, strategy_id: str) -> None:
        if strategy_id in self.strategies:
            self.strategies[strategy_id].start()
            logger.info("Strategy started", strategy_id=strategy_id)

    def stop_strategy(self, strategy_id: str) -> None:
        if strategy_id in self.strategies:
            self.strategies[strategy_id].stop()
            logger.info("Strategy stopped", strategy_id=strategy_id)

    def start_all(self) -> None:
        for sid in self.strategies:
            self.strategies[sid].start()
        logger.info("All strategies started", count=len(self.strategies))

    def stop_all(self) -> None:
        for sid in self.strategies:
            self.strategies[sid].stop()
        logger.info("All strategies stopped")

    # ── Tick routing ──────────────────────────────────────────────────────

    async def on_tick(self, tick: Tick) -> None:
        """Fan out tick to all strategies watching this symbol."""
        self.risk.update_market_price(tick)
        for sid in self.symbol_map.get(tick.symbol, []):
            strategy = self.strategies.get(sid)
            if strategy and strategy.active:
                signal = await strategy.on_tick(tick)
                if signal:
                    await self._process_signal(signal)

    async def on_candle(self, candle) -> None:
        """Fan out formed candle to all strategies watching this symbol."""
        for sid in self.symbol_map.get(candle.symbol, []):
            strategy = self.strategies.get(sid)
            if strategy and strategy.active:
                signal = await strategy.on_candle(candle)
                if signal:
                    await self._process_signal(signal)

    async def on_order_update(self, order: Order) -> None:
        """Broadcast order updates to the strategy that placed the order."""
        for strategy in self.strategies.values():
            if strategy.config.get("symbol") == order.symbol:
                await strategy.on_order_update(order)

        # Record P&L for consecutive-loss tracking on closed trades
        if order.status == OrderStatus.FILLED and order.pnl is not None:
            self.risk.record_trade_result(float(order.pnl))

    # ── Signal processing ─────────────────────────────────────────────────

    async def _process_signal(self, signal: Signal) -> None:
        """
        Gate signal through risk manager, build Order, submit to broker.
        Maps Signal actions to the correct transaction type.
        """
        if signal.action == "HOLD":
            return

        # Map signal action to transaction type
        tx_map = {
            "BUY":        TransactionType.BUY,
            "SELL":       TransactionType.SELL,
            "EXIT_LONG":  TransactionType.SELL,
            "EXIT_SHORT": TransactionType.BUY,
        }
        tx_type = tx_map.get(signal.action)
        if tx_type is None:
            logger.warning("Unknown signal action", action=signal.action)
            return

        order = Order(
            symbol           = signal.symbol,
            exchange         = "NSE",
            transaction_type = tx_type,
            order_type       = OrderType[signal.order_type],
            quantity         = signal.quantity,
            price            = signal.price,
            tag              = f"AS:{signal.strategy_id[:8]}",
        )

        # Risk gate
        allowed, reason = self.risk.validate_order(order)
        if not allowed:
            logger.warning("Order blocked by risk manager",
                           symbol=signal.symbol, reason=reason,
                           strategy_id=signal.strategy_id)
            return

        # Submit to broker
        try:
            broker_order_id = await self.broker.place_order(order)
            logger.info("Order placed",
                        symbol=signal.symbol, action=signal.action,
                        qty=signal.quantity, price=str(signal.price),
                        broker_id=broker_order_id,
                        confidence=signal.confidence,
                        reason=signal.reason)

            # Update risk manager position
            if signal.price:
                qty_signed = Decimal(str(signal.quantity))
                if tx_type == TransactionType.SELL:
                    qty_signed = -qty_signed
                self.risk.update_position(signal.symbol, qty_signed, signal.price)

        except Exception as e:
            logger.error("Order placement failed",
                         symbol=signal.symbol, error=str(e),
                         strategy_id=signal.strategy_id)

    # ── State ─────────────────────────────────────────────────────────────

    def get_all_states(self) -> dict:
        return {sid: s.get_state() for sid, s in self.strategies.items()}
