"""Paper trading: AlgoSharpCore on live Angel data, simulated fills. No real orders."""
from fastapi import APIRouter, HTTPException

from app.services.data_ingestion.angel_feed import angel_feed
from app.services.trading.runtime import get_session

router = APIRouter()


@router.get("/status")
async def status() -> dict:
    s = get_session()
    out = s.status()
    out["angel_connected"] = angel_feed.logged_in
    return out


@router.post("/start")
async def start() -> dict:
    if not angel_feed.logged_in:
        raise HTTPException(503, "Angel One is not connected: paper trading needs live data")
    s = get_session()
    s.stopped_by_user = False
    await s.start()
    return s.status()


@router.post("/stop")
async def stop() -> dict:
    s = get_session()
    s.stopped_by_user = True
    closed = await s.stop("STOPPED_BY_USER")
    return {"running": False, "closed": [t.__dict__ for t in closed]}
