import asyncio
from datetime import datetime
from decimal import Decimal
from typing import List, Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
import structlog
import numpy as np

from app.models.market import OHLCV
from app.schemas.market import Tick, OHLCV as OHLCVSchema
from app.schemas.backtest.engine import BacktestRequest, BacktestResult, BacktestMetrics
from app.services.strategy.vwap_crossover import VWAPCrossover
from app.models.order import Order, TransactionType, OrderType, OrderStatus
import uuid

logger = structlog.get_logger()

class BacktestEngine:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def run(self, request: BacktestRequest) -> BacktestResult:
        logger.info("Starting backtest", symbol=request.symbol, start=request.start_date)
        
        # 1. Initialize strategy
        # For simplicity, we hardcode VWAPCrossover for now. 
        # In prod, we'd use a registry.
        strategy = VWAPCrossover("backtest_strategy", request.strategy_config)
        strategy.start()
        
        # 2. Fetch historical data from TimescaleDB
        query = (
            select(OHLCV)
            .where(
                and_(
                    OHLCV.symbol == request.symbol,
                    OHLCV.timestamp >= request.start_date,
                    OHLCV.timestamp <= request.end_date
                )
            )
            .order_by(OHLCV.timestamp)
        )
        
        result = await self.db.execute(query)
        data = result.scalars().all()
        
        # 3. Simulation Loop
        trades = []
        equity = request.initial_capital
        equity_curve = [{"timestamp": request.start_date.isoformat(), "equity": float(equity)}]
        
        active_position = None
        
        for bar in data:
            # Simulate a tick from the bar's close
            # In high-fidelity backtests, we'd simulate multiple ticks per bar
            tick = Tick(
                symbol=bar.symbol,
                exchange="NSE",
                timestamp=bar.timestamp,
                ltp=bar.close,
                open=bar.open,
                high=bar.high,
                low=bar.low,
                close=bar.close,
                volume=bar.volume
            )
            
            signal = await strategy.on_tick(tick)
            
            if signal:
                # Simulate execution (Order model)
                order_id = str(uuid.uuid4())
                order = Order(
                    id=uuid.uuid4(),
                    client_order_id=f"BT-{order_id[:8]}",
                    symbol=signal.symbol,
                    exchange="NSE",
                    order_type=OrderType.MARKET,
                    transaction_type=TransactionType.BUY if signal.action == "BUY" else TransactionType.SELL,
                    quantity=Decimal(str(signal.quantity)),
                    price=tick.ltp,
                    average_price=tick.ltp,
                    status=OrderStatus.FILLED,
                    created_at=tick.timestamp,
                    updated_at=tick.timestamp,
                    user_id=uuid.uuid4() # Mock user
                )
                
                # Simple P&L calc for long/short
                if signal.action == "BUY":
                    active_position = {"entry": tick.ltp, "qty": signal.quantity}
                elif signal.action == "SELL" and active_position:
                    # Close long
                    pnl = (tick.ltp - active_position["entry"]) * active_position["qty"]
                    equity += pnl
                    equity_curve.append({"timestamp": tick.timestamp.isoformat(), "equity": float(equity)})
                    active_position = None
                
                trades.append(order)

        # 4. Compute Metrics
        metrics = self._calculate_metrics(trades, request.initial_capital, equity)
        
        return BacktestResult(
            request=request,
            metrics=metrics,
            trades=[], # In prod, return full list
            equity_curve=equity_curve
        )

    def _calculate_metrics(self, trades, initial, final) -> BacktestMetrics:
        total_pnl = final - initial
        return_pct = float((total_pnl / initial) * 100) if initial > 0 else 0
        
        # Mock metrics for this scaffold
        return BacktestMetrics(
            total_trades=len(trades),
            win_rate=0.5,
            profit_factor=1.5,
            max_drawdown=5.0,
            sharpe_ratio=2.1,
            total_pnl=total_pnl,
            return_pct=return_pct
        )
