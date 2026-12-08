"""
NSE market data for the terminal's screens, normalised from NSE's public MCP servers.

Display and research only: the live feed is delayed 1-5 minutes and NSE's terms
exclude real-time trading. Nothing on the order path may read from here.
"""
from __future__ import annotations

import asyncio
import math
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional

from app.core.config import settings
from app.schemas.nse import (
    NseCandle,
    NseHistoryResponse,
    NseIndexValue,
    NseIndicesResponse,
    NseMover,
    NseMoversResponse,
    NseQuote,
    NseQuotesResponse,
)
from app.services.nse.client import NseDataError, NseMcpClient, NseNotFound, TTLCache

IST = timezone(timedelta(hours=5, minutes=30))

# Cache lifetimes, matched to how often NSE refreshes each feed.
QUOTE_TTL = 30.0       # quotes / indices refresh every ~1 min upstream
INDICES_TTL = 30.0
MOVERS_TTL = 60.0      # gainers / losers refresh every 5 min upstream
HISTORY_TTL = 3600.0   # end-of-day data changes once a day

MAX_QUOTES = 50
MAX_HISTORY_MONTHS = 24
MOVER_SEGMENTS = {"": "allSec", "NIFTY": "NIFTY", "BANKNIFTY": "BANKNIFTY", "NIFTYNEXT50": "NIFTYNEXT50"}

# Common short names -> NSE's live index names. Any symbol containing a space is
# treated as an index name as-is (NSE equity symbols never contain spaces).
INDEX_ALIASES = {
    "NIFTY": "NIFTY 50",
    "NIFTY50": "NIFTY 50",
    "BANKNIFTY": "NIFTY BANK",
    "FINNIFTY": "NIFTY FIN SERVICE",
    "MIDCPNIFTY": "NIFTY MID SELECT",
    "NIFTYNEXT50": "NIFTY NEXT 50",
    "INDIAVIX": "INDIA VIX",
    "VIX": "INDIA VIX",
}


def normalise_symbol(symbol: str) -> str:
    return " ".join(symbol.strip().upper().split())


def index_name_for(symbol: str) -> Optional[str]:
    """NSE index name if `symbol` refers to an index, else None (an equity symbol)."""
    sym = normalise_symbol(symbol)
    if sym in INDEX_ALIASES:
        return INDEX_ALIASES[sym]
    if " " in sym:
        return sym
    return None


class NseDataService:
    def __init__(self, live: NseMcpClient, bhavcopy: NseMcpClient, cache: Optional[TTLCache] = None) -> None:
        self.live = live
        self.bhavcopy = bhavcopy
        self.cache = cache or TTLCache()

    @classmethod
    def from_settings(cls) -> "NseDataService":
        return cls(
            live=NseMcpClient(settings.NSE_MCP_CM_MARKET_URL),
            bhavcopy=NseMcpClient(settings.NSE_MCP_BHAVCOPY_URL),
        )

    async def aclose(self) -> None:
        await self.live.aclose()
        await self.bhavcopy.aclose()

    # ---- quotes -------------------------------------------------------------

    async def quote(self, symbol: str) -> NseQuote:
        sym = normalise_symbol(symbol)
        if not sym:
            raise NseNotFound("empty symbol")
        index_name = index_name_for(sym)
        if index_name:
            return await self.cache.get_or_fetch(
                ("index_quote", index_name), QUOTE_TTL, lambda: self._index_quote(sym, index_name)
            )
        return await self.cache.get_or_fetch(("stock_quote", sym), QUOTE_TTL, lambda: self._stock_quote(sym))

    async def quotes(self, symbols: Iterable[str]) -> NseQuotesResponse:
        unique: List[str] = []
        for s in symbols:
            sym = normalise_symbol(s)
            if sym and sym not in unique:
                unique.append(sym)
        if len(unique) > MAX_QUOTES:
            raise ValueError(f"at most {MAX_QUOTES} symbols per request")

        results = await asyncio.gather(*(self.quote(s) for s in unique), return_exceptions=True)
        quotes: List[NseQuote] = []
        errors: Dict[str, str] = {}
        for sym, res in zip(unique, results):
            if isinstance(res, NseQuote):
                quotes.append(res)
            elif isinstance(res, NseNotFound):
                errors[sym] = "not found"
            elif isinstance(res, NseDataError):
                errors[sym] = "NSE data unavailable"
            else:
                raise res  # programming error: surface it
        return NseQuotesResponse(quotes=quotes, errors=errors)

    async def _stock_quote(self, sym: str) -> NseQuote:
        data = await self.live.call_tool("cm_get_stock_quote", {"symbol": sym})
        s = data.get("stock") if isinstance(data, dict) else None
        if not s or _num(s.get("lastTradedPrice")) is None:
            raise NseNotFound(f"Symbol '{sym}' not found")
        return NseQuote(
            symbol=sym,
            kind="stock",
            ltp=_num(s.get("lastTradedPrice")),
            open=_num(s.get("openPrice")),
            high=_num(s.get("highPrice")),
            low=_num(s.get("lowPrice")),
            prev_close=_num(s.get("preClosePrice")),
            change=_num(s.get("change")),
            pct_change=_num(s.get("perChange")),
            volume=_int(s.get("volume")),
            high_52w=_num(s.get("fiftyTwoWeekHigh")),
            low_52w=_num(s.get("fiftyTwoWeekLow")),
            as_of=_ist_iso(s.get("latestTimestamp"), "%Y-%m-%d %H:%M:%S"),
        )

    async def _index_quote(self, sym: str, index_name: str) -> NseQuote:
        data = await self.live.call_tool("cm_get_index_quote", {"indexName": index_name})
        idx = data.get("index") if isinstance(data, dict) else None
        if not idx or _num(idx.get("last")) is None:
            raise NseNotFound(f"Index '{index_name}' not found")
        return NseQuote(
            symbol=sym,
            kind="index",
            ltp=_num(idx.get("last")),
            open=_num(idx.get("open")),
            high=_num(idx.get("high")),
            low=_num(idx.get("low")),
            prev_close=_num(idx.get("previousClose")),
            change=_num(idx.get("change")),
            pct_change=_num(idx.get("percChange")),
            high_52w=_num(idx.get("yearHigh")),
            low_52w=_num(idx.get("yearLow")),
            as_of=_ist_iso(idx.get("timeVal"), "%d-%b-%Y %H:%M"),
        )

    # ---- indices ------------------------------------------------------------

    async def indices(self, names: Optional[Iterable[str]] = None) -> NseIndicesResponse:
        all_values = await self.cache.get_or_fetch(("indices", "all"), INDICES_TTL, self._all_indices)
        if not names:
            return NseIndicesResponse(indices=all_values)
        by_name = {v.name.upper(): v for v in all_values}
        picked: List[NseIndexValue] = []
        missing: List[str] = []
        for raw in names:
            name = index_name_for(raw) or normalise_symbol(raw)
            if name in by_name:
                picked.append(by_name[name])
            elif name:
                missing.append(name)
        return NseIndicesResponse(indices=picked, missing=missing)

    async def _all_indices(self) -> List[NseIndexValue]:
        data = await self.live.call_tool("cm_get_live_indices", {"group": "", "nameFilter": ""})
        groups = data.get("indices") if isinstance(data, dict) else None
        if not isinstance(groups, dict):
            raise NseDataError("cm_get_live_indices: unexpected response")
        values: List[NseIndexValue] = []
        for group, rows in groups.items():
            for r in rows or []:
                last = _num(r.get("last"))
                if last is None or not r.get("indexName"):
                    continue
                values.append(NseIndexValue(
                    name=str(r["indexName"]).upper(),
                    group=group,
                    last=last,
                    prev_close=_num(r.get("previousClose")),
                    change=_num(r.get("change")),
                    pct_change=_num(r.get("percChange")),
                    open=_num(r.get("open")),
                    high=_num(r.get("high")),
                    low=_num(r.get("low")),
                    as_of=_ist_iso(r.get("timeVal"), "%d-%b-%Y %H:%M"),
                ))
        return values

    # ---- daily history ------------------------------------------------------

    async def history(self, symbol: str, months: int = 12) -> NseHistoryResponse:
        sym = normalise_symbol(symbol)
        if not sym:
            raise NseNotFound("empty symbol")
        months = max(1, min(int(months), MAX_HISTORY_MONTHS))
        index_name = index_name_for(sym)
        if index_name:
            candles = await self.cache.get_or_fetch(
                ("index_history", index_name, months), HISTORY_TTL,
                lambda: self._chained_history("get_index_history", {"indexName": index_name}, months, 12),
            )
            return NseHistoryResponse(symbol=sym, kind="index", candles=candles)
        candles = await self.cache.get_or_fetch(
            ("stock_history", sym, months), HISTORY_TTL,
            lambda: self._chained_history("get_stock_history", {"symbol": sym}, months, 3),
        )
        return NseHistoryResponse(symbol=sym, kind="stock", candles=candles)

    async def _chained_history(
        self, tool: str, base_args: Dict[str, Any], months: int, chunk_months: int
    ) -> List[NseCandle]:
        """NSE caps each call (3 months for stocks, 12 for indices); walk back with next_end_date."""
        by_date: Dict[str, NseCandle] = {}
        end_date = "today"
        for _ in range(math.ceil(months / chunk_months)):
            chunk = min(chunk_months, months)
            data = await self.bhavcopy.call_tool(tool, {**base_args, "months": chunk, "endDate": end_date})
            rows = data.get("data") if isinstance(data, dict) else None
            if not rows:
                break
            for r in rows:
                candle = _candle(r)
                if candle:
                    by_date[candle.time] = candle
            months -= chunk
            end_date = data.get("next_end_date")
            if months <= 0 or not end_date:
                break
        if not by_date:
            raise NseNotFound(f"No daily history for {base_args}")
        return [by_date[d] for d in sorted(by_date)]

    # ---- movers -------------------------------------------------------------

    async def movers(self, index: str = "", limit: int = 10) -> NseMoversResponse:
        key = normalise_symbol(index).replace(" ", "")
        if key not in MOVER_SEGMENTS:
            raise ValueError(f"index must be one of: {', '.join(k or '(all)' for k in MOVER_SEGMENTS)}")
        limit = max(1, min(int(limit), 50))
        return await self.cache.get_or_fetch(
            ("movers", key, limit), MOVERS_TTL, lambda: self._movers(key, limit)
        )

    async def _movers(self, key: str, limit: int) -> NseMoversResponse:
        data = await self.live.call_tool("nse_get_market_movers", {"indexName": key, "limit": limit})
        if not isinstance(data, dict):
            raise NseDataError("nse_get_market_movers: unexpected response")

        def rows(name: str) -> List[NseMover]:
            out = []
            for r in data.get(name) or []:
                ltp, pct = _num(r.get("ltp")), _num(r.get("perChange"))
                if not r.get("symbol") or ltp is None or pct is None:
                    continue
                out.append(NseMover(
                    symbol=str(r["symbol"]).upper(),
                    ltp=ltp,
                    prev_close=_num(r.get("prev_price")),
                    pct_change=pct,
                    volume_label=r.get("trade_quantity"),
                    turnover_label=r.get("turnover"),
                ))
            return out

        return NseMoversResponse(
            segment=data.get("segment") or MOVER_SEGMENTS[key],
            gainers=rows("gainers"),
            losers=rows("losers"),
            as_of=_utc_to_ist_iso(data.get("gainersUpdatedAt")),
        )


# ---- helpers ------------------------------------------------------------------

def _num(v: Any) -> Optional[float]:
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _int(v: Any) -> Optional[int]:
    f = _num(v)
    return int(f) if f is not None else None


def _candle(r: Dict[str, Any]) -> Optional[NseCandle]:
    date = r.get("date")
    o, h, l, c = (_num(r.get(k)) for k in ("open", "high", "low", "close"))
    # Some NSE indices (rates, bonds) publish no open/high/low; a candle needs all four.
    if not date or None in (o, h, l, c) or min(o, h, l, c) <= 0:
        return None
    return NseCandle(time=str(date)[:10], open=o, high=h, low=l, close=c, volume=_int(r.get("volume")))


def _ist_iso(value: Any, fmt: str) -> Optional[str]:
    """NSE's display timestamps are IST wall-clock time."""
    if not value:
        return None
    try:
        return datetime.strptime(str(value), fmt).replace(tzinfo=IST).isoformat()
    except ValueError:
        return None


def _utc_to_ist_iso(value: Any) -> Optional[str]:
    if not value:
        return None
    text = str(value).replace("Z", "+00:00")
    # Python's fromisoformat accepts at most 6 fractional digits; NSE sends 9.
    text = re.sub(r"\.(\d{6})\d+", r".\1", text)
    try:
        return datetime.fromisoformat(text).astimezone(IST).isoformat()
    except ValueError:
        return None


nse_data = NseDataService.from_settings()
