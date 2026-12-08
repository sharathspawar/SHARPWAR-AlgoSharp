"""Intraday candles for the charts, from Angel One SmartAPI (cached, de-duplicated)."""
from datetime import datetime, timedelta, timezone
from typing import Dict, List

from app.services.data_ingestion.angel_feed import CANDLE_INTERVALS, angel_feed
from app.services.nse.client import TTLCache

IST = timezone(timedelta(hours=5, minutes=30))

# Calendar days of history per chart interval (each within Angel's one-request limit).
LOOKBACK_DAYS: Dict[str, int] = {"1m": 5, "3m": 15, "5m": 30, "10m": 45, "15m": 60, "30m": 120, "1h": 200}
CACHE_SECONDS: Dict[str, float] = {"1m": 20, "3m": 30, "5m": 30, "10m": 60, "15m": 60, "30m": 60, "1h": 120}

for _iv, _days in LOOKBACK_DAYS.items():  # keep the table honest
    assert _days <= CANDLE_INTERVALS[_iv][1], _iv

_cache = TTLCache(max_entries=500)


def _parse(row: list) -> dict:
    ts, o, h, l, c, v = row[:6]
    t = datetime.fromisoformat(str(ts))
    if t.tzinfo is None:
        t = t.replace(tzinfo=IST)
    return {"time": int(t.timestamp()), "open": float(o), "high": float(h), "low": float(l),
            "close": float(c), "volume": int(v) if v is not None else None}


async def intraday_candles(symbol: str, interval: str, now: datetime | None = None) -> List[dict]:
    """Candles oldest first; `time` is the candle's start in Unix seconds (UTC)."""
    if interval not in LOOKBACK_DAYS:
        raise ValueError(f"interval must be one of {', '.join(LOOKBACK_DAYS)}")
    symbol = " ".join(symbol.upper().split())

    async def fetch():
        to_dt = (now or datetime.now(IST)).astimezone(IST).replace(tzinfo=None)
        from_dt = to_dt - timedelta(days=LOOKBACK_DAYS[interval])
        rows = await angel_feed.get_candles(symbol, interval, from_dt, to_dt)
        return [_parse(r) for r in rows]

    return await _cache.get_or_fetch(("candles", symbol, interval), CACHE_SECONDS[interval], fetch)
