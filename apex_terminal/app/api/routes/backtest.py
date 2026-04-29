from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.api import deps
from app.schemas.backtest.engine import BacktestRequest, BacktestResult
from app.services.backtest.engine import BacktestEngine
import structlog

logger = structlog.get_logger()
router = APIRouter()

@router.post("/run", response_model=BacktestResult)
async def run_backtest(
    request: BacktestRequest,
    db: AsyncSession = Depends(deps.get_db)
):
    """
    Executes a backtest for a specific strategy and symbol.
    """
    try:
        engine = BacktestEngine(db)
        result = await engine.run(request)
        return result
    except Exception as e:
        logger.error("Backtest Execution Error", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))
