"""Intraday chart data (Angel One SmartAPI). Market data only; orders stay on Kite."""
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from app.core.dev_state import dev_state
from app.services.data_ingestion.angel_feed import AngelError, AngelNotConnected, angel_feed
from app.services.data_ingestion.angel_session import angel_session, credentials_from_settings
from app.services.data_ingestion.intraday import LOOKBACK_DAYS, intraday_candles

router = APIRouter()


class IntradayStatus(BaseModel):
    configured: bool          # all four ANGEL_* values present in .env
    connected: bool           # logged in to Angel
    ticks_live: bool          # Angel WebSocket connected
    last_error: Optional[str]
    intervals: List[str]


class IntradayCandle(BaseModel):
    time: int                 # candle start, Unix seconds (UTC)
    open: float
    high: float
    low: float
    close: float
    volume: Optional[int]


class IntradayCandles(BaseModel):
    symbol: str
    interval: str
    source: str = "angel"
    candles: List[IntradayCandle]


@router.get("/status", response_model=IntradayStatus)
async def status() -> IntradayStatus:
    return IntradayStatus(
        configured=credentials_from_settings() is not None,
        connected=angel_feed.logged_in and dev_state.angel_authenticated,
        ticks_live=angel_feed.is_connected,
        last_error=angel_session.last_error,
        intervals=list(LOOKBACK_DAYS),
    )


@router.get("/candles", response_model=IntradayCandles)
async def candles(
    symbol: str = Query(..., min_length=1, max_length=40),
    interval: str = Query(..., description="1m, 3m, 5m, 10m, 15m, 30m or 1h"),
) -> IntradayCandles:
    interval = interval.lower()
    if interval not in LOOKBACK_DAYS:
        raise HTTPException(422, f"interval must be one of {', '.join(LOOKBACK_DAYS)}")
    try:
        rows = await intraday_candles(symbol, interval)
    except AngelNotConnected:
        raise HTTPException(503, "Angel One is not connected: intraday data unavailable")
    except KeyError:
        raise HTTPException(404, f"{symbol} not found in Angel's NSE instrument list")
    except AngelError as e:
        raise HTTPException(502, f"Angel: {e}")
    return IntradayCandles(symbol=symbol.upper(), interval=interval, candles=rows)


@router.post("/subscribe")
async def subscribe(symbol: str = Query(..., min_length=1, max_length=40)) -> dict:
    """Add a symbol to the live tick feed (charts call this when they open)."""
    if not angel_feed.logged_in:
        raise HTTPException(503, "Angel One is not connected")
    sym = " ".join(symbol.upper().split())
    await angel_feed.subscribe([sym])
    return {"subscribed": sym in angel_feed._token_map}
