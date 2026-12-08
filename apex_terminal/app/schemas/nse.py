"""Response models for /api/v1/nse: NSE public data, normalised for the terminal."""
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field

InstrumentKind = Literal["stock", "index"]


class NseQuote(BaseModel):
    symbol: str = Field(..., description="Symbol as requested, upper-cased (e.g. RELIANCE, NIFTY 50)")
    kind: InstrumentKind
    ltp: float = Field(..., description="Last traded price / last index value")
    open: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    prev_close: Optional[float] = None
    change: Optional[float] = None
    pct_change: Optional[float] = None
    volume: Optional[int] = None
    high_52w: Optional[float] = None
    low_52w: Optional[float] = None
    as_of: Optional[str] = Field(None, description="NSE timestamp of the value, ISO-8601 in IST")
    source: Literal["nse-cm-market"] = "nse-cm-market"
    delayed: bool = Field(True, description="Always true: NSE's public feed is 1-5 minutes behind")


class NseQuotesResponse(BaseModel):
    quotes: List[NseQuote]
    errors: Dict[str, str] = Field(default_factory=dict, description="Symbol -> reason, for symbols that failed")


class NseIndexValue(BaseModel):
    name: str
    group: str
    last: float
    prev_close: Optional[float] = None
    change: Optional[float] = None
    pct_change: Optional[float] = None
    open: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    as_of: Optional[str] = None


class NseIndicesResponse(BaseModel):
    indices: List[NseIndexValue]
    missing: List[str] = Field(default_factory=list, description="Requested names NSE did not return")
    source: Literal["nse-cm-market"] = "nse-cm-market"
    delayed: bool = True


class NseCandle(BaseModel):
    time: str = Field(..., description="Trading date, YYYY-MM-DD")
    open: float
    high: float
    low: float
    close: float
    volume: Optional[int] = None


class NseHistoryResponse(BaseModel):
    symbol: str
    kind: InstrumentKind
    interval: Literal["1D"] = "1D"
    candles: List[NseCandle]
    adjusted: bool = Field(False, description="Bhavcopy prices are NOT adjusted for splits / bonuses")
    source: Literal["nse-bhavcopy"] = "nse-bhavcopy"


class NseMover(BaseModel):
    symbol: str
    ltp: float
    prev_close: Optional[float] = None
    pct_change: float
    volume_label: Optional[str] = Field(None, description="Traded quantity as NSE formats it, e.g. '2.98 L'")
    turnover_label: Optional[str] = Field(None, description="Turnover as NSE formats it, e.g. '1.38 Cr'")


class NseMoversResponse(BaseModel):
    segment: str
    gainers: List[NseMover]
    losers: List[NseMover]
    as_of: Optional[str] = None
    source: Literal["nse-cm-market"] = "nse-cm-market"
    delayed: bool = True
