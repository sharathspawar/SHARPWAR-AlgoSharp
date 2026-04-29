from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from app.api import deps
from app.services.market_data import MarketDataService
from app.schemas.market import Tick, OHLCV
from app.core.config import settings

router = APIRouter()

@router.get("/quote", response_model=Tick)
async def get_quote(
    symbol: str = Query(..., description="The trading symbol, e.g., RELIANCE.NSE"),
    db: AsyncSession = Depends(deps.get_db)
):
    service = MarketDataService(db, settings.REDIS_URL)
    quote = await service.get_quote(symbol)
    if not quote:
        raise HTTPException(status_code=404, detail="Quote not found in cache")
    return quote

@router.get("/ohlcv", response_model=List[OHLCV])
async def get_ohlcv(
    symbol: str = Query(...),
    interval: str = Query("1m"),
    bars: int = Query(100, ge=1, le=2000),
    db: AsyncSession = Depends(deps.get_db)
):
    service = MarketDataService(db, settings.REDIS_URL)
    return await service.get_ohlcv(symbol, interval, bars)

@router.get("/search", response_model=List[str])
async def search_symbols(
    q: str = Query(..., min_length=2),
    db: AsyncSession = Depends(deps.get_db)
):
    service = MarketDataService(db, settings.REDIS_URL)
    return await service.search_symbols(q)
