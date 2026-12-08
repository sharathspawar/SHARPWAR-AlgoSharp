"""
Time source for strategies. Live code uses WallClock; the backtester swaps in a SimClock it
advances bar by bar, so a strategy's trading-window / cooldown / square-off logic sees the
historical time instead of today's (docs/research/README.md §3 item 4).
"""
from datetime import datetime, timedelta, timezone
from typing import Optional

IST = timezone(timedelta(hours=5, minutes=30))


class WallClock:
    """Naive IST wall-clock time (the trading-config times are IST)."""

    def now(self) -> datetime:
        return datetime.now(IST).replace(tzinfo=None)


class SimClock:
    def __init__(self, start: Optional[datetime] = None):
        self._now = start or datetime(1970, 1, 1)

    def set(self, t: datetime) -> None:
        self._now = t

    def now(self) -> datetime:
        return self._now
