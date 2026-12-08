"""Backtests on Angel One candles. Engine: app/services/backtest/engine.py."""
from datetime import timedelta

import structlog
from fastapi import APIRouter, HTTPException

from app.schemas.backtest.engine import BacktestRequest, BacktestResult
from app.services.backtest.engine import BacktestConfig, trades_as_dicts
from app.services.backtest.runner import INTERVAL_SECONDS, angel_candles, run_backtest
from app.services.data_ingestion.angel_feed import AngelError, AngelNotConnected

logger = structlog.get_logger()
router = APIRouter()


@router.post("/run", response_model=BacktestResult)
async def run(request: BacktestRequest) -> BacktestResult:
    if request.end_date <= request.start_date:
        raise HTTPException(422, "end_date must be after start_date")
    try:
        bars = await angel_candles(request.symbol, request.interval, request.start_date, request.end_date)
        daily = nifty = None
        if request.strategy == "algosharp_core":
            daily_start = request.start_date - timedelta(days=150)   # 90 sessions of history before day one
            daily = await angel_candles(request.symbol, "1d", daily_start, request.end_date)
            nifty = await angel_candles("NIFTY 50", "1d", daily_start, request.end_date)
    except AngelNotConnected:
        raise HTTPException(503, "Angel One is not connected: backtest data unavailable")
    except KeyError:
        raise HTTPException(404, f"{request.symbol} not found at Angel One")
    except AngelError as e:
        raise HTTPException(502, f"Angel: {e}")
    if bars.empty:
        raise HTTPException(404, "no candles for that range")

    cfg = BacktestConfig(initial_capital=request.initial_capital, product=request.product,
                         slippage_bps=request.slippage_bps, leverage=request.leverage,
                         bar_seconds=INTERVAL_SECONDS[request.interval])
    try:
        out = await run_backtest(request.strategy, request.symbol, bars, cfg,
                                 request.strategy_config, daily, nifty)
    except ValueError as e:
        raise HTTPException(422, str(e))
    curve = [{"time": t.isoformat(), "equity": round(float(v), 2)} for t, v in out.equity_curve.items()]
    return BacktestResult(request=request, data_source="angel", bars=len(bars), metrics=out.metrics,
                          trades=trades_as_dicts(out.trades), equity_curve=curve,
                          rejected_orders=out.rejected_orders)
