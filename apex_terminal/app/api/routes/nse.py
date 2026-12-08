"""
/api/v1/nse: NSE public market data for display screens (watchlist, index strip,
scanner, daily chart). Delayed 1-5 minutes; never use it on the order path.
"""
from typing import List

from fastapi import APIRouter, HTTPException, Query

from app.schemas.nse import (
    NseHistoryResponse,
    NseIndicesResponse,
    NseMoversResponse,
    NseQuote,
    NseQuotesResponse,
)
from app.services.nse.client import NseDataError, NseNotFound
from app.services.nse.service import MAX_HISTORY_MONTHS, MAX_QUOTES, nse_data

router = APIRouter()


def _split(csv: str) -> List[str]:
    return [part for part in (p.strip() for p in csv.split(",")) if part]


def _unavailable(exc: NseDataError) -> HTTPException:
    return HTTPException(status_code=502, detail=f"NSE data unavailable: {exc}")


@router.get("/quote", response_model=NseQuote)
async def get_quote(symbol: str = Query(..., min_length=1, description="RELIANCE, or an index: NIFTY 50, BANKNIFTY, INDIA VIX")):
    try:
        return await nse_data.quote(symbol)
    except NseNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except NseDataError as exc:
        raise _unavailable(exc)


@router.get("/quotes", response_model=NseQuotesResponse)
async def get_quotes(symbols: str = Query(..., min_length=1, description=f"Comma-separated, at most {MAX_QUOTES}")):
    try:
        return await nse_data.quotes(_split(symbols))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.get("/indices", response_model=NseIndicesResponse)
async def get_indices(names: str = Query("", description="Comma-separated index names; empty for all ~140")):
    try:
        return await nse_data.indices(_split(names))
    except NseDataError as exc:
        raise _unavailable(exc)


@router.get("/history", response_model=NseHistoryResponse)
async def get_history(
    symbol: str = Query(..., min_length=1),
    months: int = Query(12, ge=1, le=MAX_HISTORY_MONTHS),
):
    try:
        return await nse_data.history(symbol, months)
    except NseNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except NseDataError as exc:
        raise _unavailable(exc)


@router.get("/movers", response_model=NseMoversResponse)
async def get_movers(
    index: str = Query("", description="Empty for all securities, or NIFTY, BANKNIFTY, NIFTYNEXT50"),
    limit: int = Query(10, ge=1, le=50),
):
    try:
        return await nse_data.movers(index, limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except NseDataError as exc:
        raise _unavailable(exc)
