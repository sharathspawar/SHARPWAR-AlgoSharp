"""The app's single paper-trading session, started automatically once Angel is connected."""
import asyncio
from typing import Optional

import structlog

from app.core.config import settings
from app.core.trading_config import STOCK_UNIVERSE
from app.schemas.market import Tick
from app.services.data_ingestion.angel_feed import angel_feed
from app.services.events.calendar import EventCalendar
from app.services.trading.paper_broker import PaperBroker
from app.services.trading.session import TradingSession
from app.services.websocket_manager import ws_manager

logger = structlog.get_logger()

_session: Optional[TradingSession] = None


def configured_symbols() -> list:
    raw = [s.strip().upper() for s in settings.PAPER_SYMBOLS.split(",") if s.strip()]
    return raw or list(STOCK_UNIVERSE)


async def _broadcast(event: dict) -> None:
    await ws_manager.broadcast_to_all({"type": "PAPER", "payload": event})


def get_session() -> TradingSession:
    global _session
    if _session is None:
        broker = PaperBroker(capital=settings.PAPER_CAPITAL, log_path=settings.PAPER_LOG_PATH)
        calendar = None
        if settings.EVENT_FILTER:
            calendar = EventCalendar.load(results_path=settings.EVENTS_RESULTS_PATH or None)
        _session = TradingSession(configured_symbols(), angel_feed.get_candles, capital=settings.PAPER_CAPITAL,
                                  broker=broker, on_event=_broadcast, event_calendar=calendar)
    return _session


async def on_tick(tick: Tick) -> None:
    if _session is not None and _session.running:
        await _session.on_tick(tick)


async def autostart_forever(poll_s: float = 30.0) -> None:
    """Start paper trading as soon as Angel is logged in (if PAPER_TRADING is on)."""
    while True:
        try:
            if settings.PAPER_TRADING and angel_feed.logged_in:
                s = get_session()
                if not s.running and not getattr(s, "stopped_by_user", False):
                    await s.start()
        except Exception as e:
            logger.error("Paper autostart failed", error=str(e))
        await asyncio.sleep(poll_s)
