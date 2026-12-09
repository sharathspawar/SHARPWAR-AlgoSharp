from typing import Optional
from pydantic import field_validator
from pydantic_settings import BaseSettings
import secrets
import os

class Settings(BaseSettings):
    PROJECT_NAME: str = "APEX TRADING TERMINAL"
    API_V1_STR: str = "/api/v1"
    # Set per install by `algosharp.py setup`; the fallback is random per process (tokens don't
    # survive a restart) rather than a public default anyone could use to forge tokens.
    SECRET_KEY: str = os.getenv("SECRET_KEY") or secrets.token_urlsafe(48)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 11520 # 8 days
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", 
        "postgresql+asyncpg://apex_user:apex_password@localhost:5432/apex_db"
    )
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    KAFKA_BOOTSTRAP_SERVERS: str = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    DEV_MODE: bool = os.getenv("DEV_MODE", "true").lower() == "true"

    # Zerodha / Kite Connect
    KITE_API_KEY: Optional[str] = os.getenv("KITE_API_KEY")
    KITE_API_SECRET: Optional[str] = os.getenv("KITE_API_SECRET")

    # Shoonya / Finvasia
    SHOONYA_USER_ID: Optional[str] = os.getenv("SHOONYA_USER_ID")
    SHOONYA_PASSWORD: Optional[str] = os.getenv("SHOONYA_PASSWORD")
    SHOONYA_API_KEY: Optional[str] = os.getenv("SHOONYA_API_KEY")
    SHOONYA_VENDOR_CODE: Optional[str] = os.getenv("SHOONYA_VENDOR_CODE")
    SHOONYA_IMEI: Optional[str] = os.getenv("SHOONYA_IMEI", "abc12345")

    # NSE public MCP servers (display / research data only, see app/services/nse)
    NSE_MCP_CM_MARKET_URL: str = os.getenv("NSE_MCP_CM_MARKET_URL", "https://mcp.nseindia.in/cmmkt/mcp")
    NSE_MCP_BHAVCOPY_URL: str = os.getenv("NSE_MCP_BHAVCOPY_URL", "https://mcp.nseindia.in/bhavcopy/cm/mcp")

    # Angel One SmartAPI: market data only (orders stay on Kite). Put these in
    # apex_terminal/.env (git-ignored). With all four set, the backend logs in at
    # startup and again every morning. ANGEL_MPIN is the 4-digit login PIN;
    # ANGEL_TOTP_SECRET is the text key shown once when TOTP is enabled.
    ANGEL_API_KEY: Optional[str] = None
    ANGEL_CLIENT_CODE: Optional[str] = None
    ANGEL_MPIN: Optional[str] = None
    ANGEL_TOTP_SECRET: Optional[str] = None
    ANGEL_RELOGIN_IST: str = "08:00"  # daily session refresh time (sessions expire overnight)

    # Paper trading: AlgoSharpCore on live Angel data with simulated fills (no real orders).
    # Starts automatically once Angel is connected. Symbols default to the trading universe.
    PAPER_TRADING: bool = True
    PAPER_CAPITAL: float = 10_000.0
    PAPER_SYMBOLS: str = ""            # comma-separated; empty = STOCK_UNIVERSE in trading_config
    PAPER_LOG_PATH: str = "logs/paper_trades.jsonl"
    # Block new entries around scheduled events (app/services/events/calendar.py). Default OFF until the
    # backtest shows it helps; company results dates are read from EVENTS_RESULTS_PATH if given.
    EVENT_FILTER: bool = False
    EVENTS_RESULTS_PATH: str = ""

    # Browser origins allowed to call the API (comma separated). Others get 403 on
    # state-changing requests and WebSocket handshakes; see app/core/origin_guard.py.
    # The built dashboard is served by this backend on :8000 (same origin); :5173 is the Vite dev server.
    CORS_ORIGINS: str = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:8000,http://127.0.0.1:8000,http://localhost:5173,http://127.0.0.1:5173")

    # MASTER SWITCH for real orders. False (default): no order ever reaches a broker, even if a
    # Kite token is supplied; exits and the kill switch run in paper/dev mode. Set true in .env only
    # after reading docs/KITE_ORDERS.md (static IP, SEBI rules) and accepting the risk.
    LIVE_TRADING_ENABLED: bool = False

    # Append-only log of position-monitor exits (also read by the Claude trade agent).
    TRADE_LOG_PATH: str = os.getenv("TRADE_LOG_PATH", "logs/claudeTrade.log")

    @field_validator("SECRET_KEY", mode="before")
    @classmethod
    def _non_empty_secret(cls, v):
        return v or secrets.token_urlsafe(48)

    class Config:
        case_sensitive = True
        env_file = ".env"   # apex_terminal/.env when run from apex_terminal/
        extra = "ignore"    # unrelated keys in .env are not an error

settings = Settings()
