"""
Angel One SmartAPI — Live Data Feed for Apex Terminal.

Provides tick-level LTP data via WebSocket (primary) and REST polling fallback.
Used ONLY as data feed — order execution stays on Zerodha/Kite.

Auth flow:
  POST /angel/login  {client_code, password, totp_secret}
  → authenticates once, stores tokens in dev_state
  → WebSocket auto-starts and subscribes to monitored symbols

Instrument token resolution:
  Downloads Angel's scrip master JSON once per session and caches it.
  Looks up NSE symbol → token for WebSocket subscription.
"""

import asyncio
import json
import time
import threading
import requests
import structlog
from datetime import datetime
from decimal import Decimal
from typing import List, Callable, Awaitable, Dict, Optional

import pyotp
from SmartApi import SmartConnect
from SmartApi.smartWebSocketV2 import SmartWebSocketV2

from app.services.data_ingestion.base import DataSource
from app.schemas.market import Tick

logger = structlog.get_logger()

SCRIP_MASTER_URL = "https://margincalculator.angelbroking.com/OpenAPI_File/files/OpenAPIScripMaster.json"

# NSE exchange type for Angel WebSocket
NSE_CM = 1

# NSE index aliases used elsewhere in the app -> Angel's index names.
INDEX_ALIASES = {"NIFTY": "NIFTY 50", "BANKNIFTY": "NIFTY BANK", "FINNIFTY": "NIFTY FIN SERVICE"}

# Angel getCandleData intervals and the most days one request may span.
CANDLE_INTERVALS = {
    "1m": ("ONE_MINUTE", 30),
    "3m": ("THREE_MINUTE", 60),
    "5m": ("FIVE_MINUTE", 100),
    "10m": ("TEN_MINUTE", 100),
    "15m": ("FIFTEEN_MINUTE", 200),
    "30m": ("THIRTY_MINUTE", 200),
    "1h": ("ONE_HOUR", 400),
    "1d": ("ONE_DAY", 2000),
}


class AngelError(RuntimeError):
    """Angel rejected a request (message from Angel included)."""


class AngelNotConnected(AngelError):
    """No Angel session."""


class AngelSymbolNotFound(KeyError):
    """The symbol is not in Angel's NSE instrument list (renamed, delisted or mistyped)."""


# Subscription mode — 1=LTP only (fastest), 2=Quote, 3=SnapQuote
LTP_MODE = 1


class AngelFeed(DataSource):
    """
    Angel One SmartAPI data feed.
    WebSocket for real-time ticks, REST fallback if WebSocket drops.
    """

    def __init__(self):
        self._smart: Optional[SmartConnect] = None
        self._ws: Optional[SmartWebSocketV2] = None
        self._callback: Optional[Callable[[Tick], Awaitable[None]]] = None
        self._subscribed_symbols: List[str] = []
        self._token_map: Dict[str, str] = {}       # symbol → Angel token
        self._reverse_map: Dict[str, str] = {}     # Angel token → symbol
        self._scrip_master: Optional[list] = None
        self._equity_tokens: Dict[str, str] = {}
        self._index_tokens: Dict[str, str] = {}
        self._started = False
        self._connected = False
        self._loop: Optional[asyncio.AbstractEventLoop] = None

        # Credentials stored after login
        self.api_key: Optional[str] = None
        self.client_code: Optional[str] = None
        self.auth_token: Optional[str] = None
        self.feed_token: Optional[str] = None

    # ------------------------------------------------------------------ #
    #  Auth                                                                #
    # ------------------------------------------------------------------ #

    async def login(self, api_key: str, client_code: str, password: str, totp_secret: str) -> bool:
        """
        Authenticate with Angel SmartAPI.
        totp_secret: the base32 TOTP secret from Angel One app setup.
        """
        try:
            self.api_key = api_key
            self.client_code = client_code
            self._smart = SmartConnect(api_key=api_key)

            totp = pyotp.TOTP(totp_secret).now()
            data = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self._smart.generateSession(client_code, password, totp)
            )

            if data.get("status"):
                self.auth_token = data["data"]["jwtToken"]
                self.feed_token = data["data"]["feedToken"]
                logger.info("Angel SmartAPI authenticated", client_code=client_code)
                return True
            else:
                logger.error("Angel auth failed", message=data.get("message"))
                return False

        except Exception as e:
            logger.error("Angel login error", error=str(e))
            return False

    # ------------------------------------------------------------------ #
    #  Scrip master — symbol → token lookup                               #
    # ------------------------------------------------------------------ #

    async def _load_scrip_master(self):
        """Download and cache Angel's instrument master: NSE cash equities and NSE indices."""
        if self._scrip_master is not None:
            return
        try:
            logger.info("Downloading Angel scrip master...")
            resp = await asyncio.get_event_loop().run_in_executor(
                None, lambda: requests.get(SCRIP_MASTER_URL, timeout=30)
            )
            self.load_instruments(resp.json())
        except Exception as e:
            logger.error("Scrip master download failed", error=str(e))
            self._scrip_master = None  # retry on the next lookup

    def load_instruments(self, all_instruments: list) -> None:
        """
        Index the scrip master. Angel names NSE equities "<SYMBOL>-EQ" (e.g. "SBIN-EQ",
        bare symbol in "name") and indices by display name (e.g. "Nifty 50", type AMXIDX).
        """
        self._scrip_master = [
            i for i in all_instruments
            if i.get("exch_seg") == "NSE" and i.get("instrumenttype") in ("", "EQ", None, "AMXIDX")
        ]
        self._equity_tokens = {}
        self._index_tokens = {}
        for inst in self._scrip_master:
            sym = str(inst.get("symbol", "")).upper()
            if inst.get("instrumenttype") == "AMXIDX":
                self._index_tokens[sym] = inst["token"]
                if inst.get("name"):
                    self._index_tokens.setdefault(str(inst["name"]).upper(), inst["token"])
            elif sym.endswith("-EQ"):
                self._equity_tokens[sym[:-3]] = inst["token"]
            elif sym.endswith("-BE"):  # trade-for-trade series: use only if there is no EQ line
                self._equity_tokens.setdefault(sym[:-3], inst["token"])
        logger.info("Scrip master loaded", equities=len(self._equity_tokens), indices=len(self._index_tokens))

    def _resolve_token(self, symbol: str) -> Optional[str]:
        """NSE symbol ("SBIN") or index name ("NIFTY 50", "NIFTY BANK") to Angel token."""
        if not self._scrip_master:
            return None
        key = " ".join(symbol.upper().split())
        key = INDEX_ALIASES.get(key, key)
        return self._equity_tokens.get(key) or self._index_tokens.get(key)

    async def resolve_tokens(self, symbols: List[str]) -> Dict[str, str]:
        """Resolve a list of NSE symbols to tokens. Returns {symbol: token}."""
        await self._load_scrip_master()
        result = {}
        for sym in symbols:
            token = self._resolve_token(sym)
            if token:
                result[sym] = token
                self._token_map[sym] = token
                self._reverse_map[token] = sym
                logger.info("Token resolved", symbol=sym, token=token)
            else:
                logger.warning("Token not found for symbol", symbol=sym)
        return result

    # ------------------------------------------------------------------ #
    #  WebSocket                                                           #
    # ------------------------------------------------------------------ #

    def _on_data(self, wsapp, message):
        """Fired on every tick from Angel WebSocket."""
        try:
            token = str(message.get("token", ""))
            ltp = float(message.get("last_traded_price", 0)) / 100  # Angel sends paise
            symbol = self._reverse_map.get(token)
            if not symbol or ltp <= 0:
                return

            # Build minimal Tick and fire callback
            tick = Tick(
                symbol=symbol,
                exchange="NSE",
                timestamp=datetime.now(),
                ltp=Decimal(str(ltp)),
                open=Decimal(str(float(message.get("open_price_of_the_day", ltp * 100)) / 100)),
                high=Decimal(str(float(message.get("high_price_of_the_day", ltp * 100)) / 100)),
                low=Decimal(str(float(message.get("low_price_of_the_day", ltp * 100)) / 100)),
                close=Decimal(str(float(message.get("closed_price", ltp * 100)) / 100)),
                volume=int(message.get("volume_trade_for_the_day", 0)),
            )

            if self._callback and self._loop:
                asyncio.run_coroutine_threadsafe(self._callback(tick), self._loop)

        except Exception as e:
            logger.warning("Tick parse error", error=str(e))

    def _on_open(self, wsapp):
        logger.info("Angel WebSocket connected")
        self._connected = True
        self._send_subscription()

    def _on_error(self, wsapp, error):
        logger.error("Angel WebSocket error", error=str(error))
        self._connected = False

    def _on_close(self, wsapp):
        logger.warning("Angel WebSocket closed — will retry in 5s")
        self._connected = False

    def _send_subscription(self):
        """Subscribe to all currently tracked tokens."""
        if not self._ws or not self._token_map:
            return
        token_list = [{"exchangeType": NSE_CM, "tokens": list(self._token_map.values())}]
        self._ws.subscribe("apex_feed", LTP_MODE, token_list)
        logger.info("Angel WebSocket subscribed", symbols=list(self._token_map.keys()))

    def _run_ws_thread(self):
        """Run the WebSocket in a background thread (Angel SDK is sync)."""
        while True:
            try:
                self._ws = SmartWebSocketV2(
                    self.auth_token,
                    self.api_key,
                    self.client_code,
                    self.feed_token,
                )
                self._ws.on_open = self._on_open
                self._ws.on_data = self._on_data
                self._ws.on_error = self._on_error
                self._ws.on_close = self._on_close
                self._ws.connect()
            except Exception as e:
                logger.error("WebSocket thread error", error=str(e))
            time.sleep(5)  # reconnect after 5s on any error

    # ------------------------------------------------------------------ #
    #  REST fallback poller — used when WebSocket is down                 #
    # ------------------------------------------------------------------ #

    async def _rest_poller(self, interval: float = 1.0):
        """Poll Angel REST LTP every `interval` seconds as WebSocket fallback."""
        logger.info("Angel REST fallback poller started")
        while True:
            try:
                if not self._connected and self._smart and self._subscribed_symbols:
                    exchange_tokens = {"NSE": [self._token_map[s] for s in self._subscribed_symbols if s in self._token_map]}
                    data = await asyncio.get_event_loop().run_in_executor(
                        None, lambda: self._smart.getMarketData(LTP_MODE, exchange_tokens)
                    )
                    if data.get("status") and data.get("data"):
                        for item in data["data"].get("fetched", []):
                            token = str(item.get("symbolToken", ""))
                            ltp = float(item.get("ltp", 0))
                            symbol = self._reverse_map.get(token)
                            if symbol and ltp > 0 and self._callback:
                                tick = Tick(
                                    symbol=symbol, exchange="NSE",
                                    timestamp=datetime.now(),
                                    ltp=Decimal(str(ltp)),
                                    open=Decimal(str(ltp)), high=Decimal(str(ltp)),
                                    low=Decimal(str(ltp)), close=Decimal(str(ltp)),
                                    volume=0,
                                )
                                await self._callback(tick)
            except Exception as e:
                logger.warning("REST poller error", error=str(e))
            await asyncio.sleep(interval)

    # ------------------------------------------------------------------ #
    #  DataSource interface                                                #
    # ------------------------------------------------------------------ #

    async def connect(self):
        """Start WebSocket feed in background thread + REST fallback."""
        if not self.auth_token:
            raise RuntimeError("Must call login() before connect()")
        if self._started:
            # Already running: drop the socket so the thread reconnects with the new token.
            if self._ws:
                try:
                    self._ws.close_connection()
                except Exception:
                    pass
            return
        self._started = True
        self._loop = asyncio.get_event_loop()
        t = threading.Thread(target=self._run_ws_thread, daemon=True)
        t.start()
        asyncio.create_task(self._rest_poller(interval=1.0))
        logger.info("Angel feed started (WebSocket + REST fallback)")

    async def disconnect(self):
        if self._ws:
            try:
                self._ws.close_connection()
            except Exception:
                pass
        self._connected = False
        logger.info("Angel feed disconnected")

    async def subscribe(self, symbols: List[str]):
        """Resolve tokens and subscribe to symbols."""
        await self.resolve_tokens(symbols)
        self._subscribed_symbols = list(set(self._subscribed_symbols + symbols))
        if self._connected:
            self._send_subscription()

    async def unsubscribe(self, symbols: List[str]):
        for s in symbols:
            self._subscribed_symbols = [x for x in self._subscribed_symbols if x != s]
            self._token_map.pop(s, None)

    @property
    def logged_in(self) -> bool:
        return self._smart is not None and self.auth_token is not None

    async def get_candles(self, symbol: str, interval: str, from_dt: datetime, to_dt: datetime) -> List[list]:
        """
        Historical candles from Angel: [[iso_time, open, high, low, close, volume], ...], oldest first.
        Times are IST ("2026-12-08T09:15:00+05:30"). Raises AngelNotConnected / AngelError / KeyError.
        """
        if not self.logged_in:
            raise AngelNotConnected("Angel is not logged in")
        angel_interval, _max_days = CANDLE_INTERVALS[interval]
        await self._load_scrip_master()
        token = self._resolve_token(symbol)
        if token is None:
            raise AngelSymbolNotFound(symbol)
        params = {
            "exchange": "NSE",
            "symboltoken": token,
            "interval": angel_interval,
            "fromdate": from_dt.strftime("%Y-%m-%d %H:%M"),
            "todate": to_dt.strftime("%Y-%m-%d %H:%M"),
        }
        resp = await asyncio.get_event_loop().run_in_executor(None, lambda: self._smart.getCandleData(params))
        if not resp or not resp.get("status"):
            raise AngelError((resp or {}).get("message") or "Angel candle request failed")
        return resp.get("data") or []

    def set_callback(self, callback: Callable[[Tick], Awaitable[None]]):
        self._callback = callback

    @property
    def is_connected(self) -> bool:
        return self._connected


# Singleton — shared across the app
angel_feed = AngelFeed()
