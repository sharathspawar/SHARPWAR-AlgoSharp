"""
Keeps an Angel One SmartAPI session alive for market data.

With ANGEL_API_KEY, ANGEL_CLIENT_CODE, ANGEL_MPIN and ANGEL_TOTP_SECRET set, the
backend logs in at startup (TOTP generated from the secret), starts the live tick
feed, and logs in again every morning at ANGEL_RELOGIN_IST, because Angel sessions
expire overnight. A failed login is retried every few minutes and its reason is
kept for /api/v1/intraday/status. Credentials never leave this process.
"""
import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import List, Optional

import structlog

from app.core.config import settings
from app.core.dev_state import dev_state
from app.services.data_ingestion.angel_feed import angel_feed

logger = structlog.get_logger()

IST = timezone(timedelta(hours=5, minutes=30))
RETRY_SECONDS = 300

DEFAULT_SYMBOLS = [
    "NIFTY 50", "NIFTY BANK",
    "RELIANCE", "HDFCBANK", "INFY", "TCS", "SBIN",
]


@dataclass
class AngelCredentials:
    api_key: str
    client_code: str
    pin: str
    totp_secret: str


def credentials_from_settings() -> Optional[AngelCredentials]:
    vals = (settings.ANGEL_API_KEY, settings.ANGEL_CLIENT_CODE, settings.ANGEL_MPIN, settings.ANGEL_TOTP_SECRET)
    if not all(v and v.strip() for v in vals):
        return None
    return AngelCredentials(*(v.strip() for v in vals))


class AngelSession:
    def __init__(self):
        self.last_error: Optional[str] = None
        self.last_login_at: Optional[datetime] = None
        self._lock = asyncio.Lock()

    async def login(self, creds: AngelCredentials, extra_symbols: Optional[List[str]] = None) -> bool:
        from app.services.position_monitor import on_angel_tick  # avoid an import cycle

        async with self._lock:
            ok = await angel_feed.login(creds.api_key, creds.client_code, creds.pin, creds.totp_secret)
            if not ok:
                self.last_error = "Angel rejected the login (check client code, MPIN and TOTP secret)"
                dev_state.angel_authenticated = False
                return False
            angel_feed.set_callback(on_angel_tick)
            await angel_feed.connect()
            symbols = list(dict.fromkeys(DEFAULT_SYMBOLS + list(dev_state.monitored_trades) + (extra_symbols or [])))
            await angel_feed.subscribe(symbols)
            dev_state.angel_authenticated = True
            dev_state.angel_client_code = creds.client_code
            self.last_error = None
            self.last_login_at = datetime.now(IST)
            logger.info("Angel session live", symbols=len(symbols))
            return True

    async def run_forever(self) -> None:
        """Background task: log in now, then every morning. Does nothing without credentials."""
        creds = credentials_from_settings()
        if creds is None:
            self.last_error = None
            logger.info("Angel credentials not set; intraday charts disabled")
            return
        while True:
            try:
                ok = await self.login(creds)
            except Exception as e:  # never let the loop die
                ok = False
                self.last_error = f"Angel login error: {e}"
                logger.error("Angel login error", error=str(e))
            await asyncio.sleep(seconds_until_next_relogin(datetime.now(IST)) if ok else RETRY_SECONDS)


def seconds_until_next_relogin(now: datetime) -> float:
    hh, mm = (int(x) for x in settings.ANGEL_RELOGIN_IST.split(":"))
    nxt = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if nxt <= now:
        nxt += timedelta(days=1)
    return (nxt - now).total_seconds()


angel_session = AngelSession()
