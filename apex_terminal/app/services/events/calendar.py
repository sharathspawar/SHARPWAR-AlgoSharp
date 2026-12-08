"""
Scheduled-event entry filter: no NEW entries around market-moving scheduled events.
Exits are never blocked.

Rules:
  * Market-wide events (app/data/market_events.json, official RBI / MoSPI schedules):
      same_day      → no entries in any stock on that date (RBI decisions, ~10:00 IST);
      next_session  → no entries on the first weekday after the date (CPI / IIP / GDP are
                      released after market hours).
  * Company results (optional JSON {SYMBOL: [iso datetime, ...]}): no entries in that stock on
    the announcement date (if a weekday) and the next weekday. Announcement times vary and
    results often land on Saturdays, so both days are covered.

"Next weekday" skips weekends but not exchange holidays: a holiday just means the block falls on
a day with no trading, which is harmless (it can only shorten the blocked window).
"""
from __future__ import annotations

import json
import pathlib
from datetime import date, datetime, timedelta
from typing import Dict, Iterable, List, Optional

DEFAULT_MACRO_PATH = pathlib.Path(__file__).resolve().parents[2] / "data" / "market_events.json"


def next_weekday(d: date) -> date:
    d = d + timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


class EventCalendar:
    def __init__(self, macro_events: Iterable[dict] = (), results: Optional[Dict[str, List[str]]] = None,
                 use_macro: bool = True, use_results: bool = True):
        self.market: Dict[date, str] = {}
        self.stock: Dict[str, Dict[date, str]] = {}
        if use_macro:
            for e in macro_events:
                d = date.fromisoformat(e["date"])
                day = d if e.get("effect") == "same_day" else next_weekday(d)
                label = f"{e['type']} {'today' if day == d else f'released {d:%d %b}'}"
                self.market[day] = f"{self.market[day]}, {label}" if day in self.market else label
        if use_results and results:
            for sym, stamps in results.items():
                days: Dict[date, str] = {}
                for s in stamps:
                    d = datetime.fromisoformat(s).date()
                    if d.weekday() < 5:
                        days[d] = f"{sym} results today"
                    days[next_weekday(d)] = f"{sym} results {d:%d %b}"
                self.stock[sym.upper()] = days

    @classmethod
    def load(cls, macro_path: Optional[str] = None, results_path: Optional[str] = None,
             use_macro: bool = True, use_results: bool = True) -> "EventCalendar":
        macro = json.loads(pathlib.Path(macro_path or DEFAULT_MACRO_PATH).read_text())["events"] if use_macro else []
        results = None
        if use_results and results_path and pathlib.Path(results_path).exists():
            results = json.loads(pathlib.Path(results_path).read_text())
        return cls(macro, results, use_macro, use_results)

    def block_reason(self, symbol: str, day: date) -> Optional[str]:
        if day in self.market:
            return f"scheduled event: {self.market[day]}"
        s = self.stock.get(symbol.upper(), {})
        if day in s:
            return f"scheduled event: {s[day]}"
        return None

    def summary(self) -> dict:
        return {"market_days": len(self.market), "stocks_with_results": len(self.stock)}
