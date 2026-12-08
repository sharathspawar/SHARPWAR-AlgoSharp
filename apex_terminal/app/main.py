import pathlib
import structlog
import asyncio
import uuid
import json
import time
import httpx
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.origin_guard import OriginGuard
from app.api.routes import auth, websocket, market, orders, ai, backtest, nse, intraday, paper, admin_settings
from app.services.websocket_manager import ws_manager
from app.core.dev_state import dev_state
from app.services.position_monitor import register_trade, deregister_trade, start_kite_tick_poller, on_angel_tick, _kite_client
from app.services.kill_switch import kill_all, resume_trading
from app.services.data_ingestion.angel_session import AngelCredentials, angel_session
from app.services.trading import runtime as trading_runtime
from app.services.data_ingestion.angel_feed import angel_feed
from app.services.nse.service import nse_data

# Configure structured logging
structlog.configure(
    processors=[
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer(),
    ]
)
logger = structlog.get_logger()

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    description="Professional Algorithmic Trading Platform API"
)

# Set up CORS
ALLOWED_ORIGINS = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Added last so it runs first: other websites cannot drive the API from a browser tab.
app.add_middleware(OriginGuard, allowed_origins=ALLOWED_ORIGINS)

# Include routers
app.include_router(auth.router, prefix=f"{settings.API_V1_STR}/auth", tags=["auth"])
app.include_router(websocket.router, prefix=f"{settings.API_V1_STR}/ws", tags=["websocket"])
app.include_router(market.router, prefix=f"{settings.API_V1_STR}/market", tags=["market"])
app.include_router(orders.router, prefix=f"{settings.API_V1_STR}/orders", tags=["orders"])
app.include_router(ai.router, prefix=f"{settings.API_V1_STR}/ai", tags=["ai"])
app.include_router(backtest.router, prefix=f"{settings.API_V1_STR}/backtest", tags=["backtest"])
app.include_router(admin_settings.router, prefix=f"{settings.API_V1_STR}/admin/settings", tags=["settings"])
app.include_router(paper.router, prefix=f"{settings.API_V1_STR}/paper", tags=["paper"])
app.include_router(intraday.router, prefix=f"{settings.API_V1_STR}/intraday", tags=["intraday"])
app.include_router(nse.router, prefix=f"{settings.API_V1_STR}/nse", tags=["nse"])

@app.get("/health")
async def health_check():
    return {"status": "ok", "project": settings.PROJECT_NAME, "live_trading_enabled": settings.LIVE_TRADING_ENABLED}

@app.websocket("/ws")
async def websocket_root(websocket: WebSocket):
    client_id = str(uuid.uuid4())
    await ws_manager.connect(client_id, websocket)
    try:
        while True:
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
                if msg.get("type") == "ping":
                    await websocket.send_text(json.dumps({"type": "pong"}))
            except Exception:
                pass
    except WebSocketDisconnect:
        await ws_manager.disconnect(client_id)

def _refuse_if_halted():
    if dev_state.trading_halted:
        raise HTTPException(status_code=423, detail=f"Trading halted ({dev_state.halt_reason}). Resume before placing orders.")

@app.post("/order/place")
async def place_order_direct(request: Request):
    _refuse_if_halted()
    body = await request.json()
    order = {
        "order_id": str(uuid.uuid4())[:8],
        "symbol": body.get("symbol"),
        "side": body.get("side"),
        "qty": body.get("qty"),
        "price": body.get("price"),
        "status": "PLACED",
        "timestamp": time.time()
    }
    dev_state.orders.append(order)
    await ws_manager.broadcast_to_all({"type": "ORDER", "payload": order})
    return {"status": "success", "order_id": order["order_id"]}

@app.post("/order/killall")
async def kill_all_route():
    """Halt trading, stop the monitor, cancel pending broker orders, square off net positions."""
    report = await kill_all(_kite_client(), reason="manual kill switch")
    paper_closed = await trading_runtime.get_session().flatten("KILL_SWITCH")
    report["paper_closed"] = [t.symbol for t in paper_closed]
    await ws_manager.broadcast_to_all({"type": "KILL_SWITCH", "payload": report})
    await ws_manager.broadcast_portfolio(dev_state.equity, dev_state.daily_pnl, dev_state.positions, dev_state.holdings)
    return report

@app.post("/order/resume")
async def resume_route():
    """Lift the kill-switch halt. Does not reopen anything."""
    resume_trading()
    await ws_manager.broadcast_to_all({"type": "KILL_SWITCH", "payload": {"halted": False}})
    return {"halted": False}

@app.post("/trade-event")
async def trade_event(request: Request):
    """Gemini posts here after every trade via Kite MCP."""
    body = await request.json()
    body["timestamp"] = time.time()
    dev_state.trade_events.append(body)
    await ws_manager.broadcast_trade_event(body)
    await ws_manager.broadcast_portfolio(
        dev_state.equity,
        dev_state.daily_pnl,
        dev_state.positions,
        dev_state.holdings
    )
    return {"status": "ok"}

@app.post("/holdings/sync")
async def sync_holdings(request: Request):
    """Update the dashboard with live holdings from Zerodha."""
    body = await request.json()
    # Expecting a list of holdings in the payload
    holdings = body.get("holdings", [])
    dev_state.holdings = holdings
    await ws_manager.broadcast_portfolio(
        dev_state.equity,
        dev_state.daily_pnl,
        dev_state.positions,
        dev_state.holdings
    )
    return {"status": "ok", "count": len(holdings)}

@app.get("/state")
async def get_state():
    return {
        "equity": dev_state.equity,
        "daily_pnl": dev_state.daily_pnl,
        "positions": dev_state.positions,
        "holdings": dev_state.holdings,
        "orders": dev_state.orders[-20:],
        "trade_events": dev_state.trade_events[-10:],
        "prices": dev_state.prices,
        "trading_halted": dev_state.trading_halted,
        "halt_reason": dev_state.halt_reason,
        "last_kill_report": dev_state.last_kill_report,
    }

WATCHLIST_SYMBOLS = [
    "NSE:ATHERENERG", "NSE:COALINDIA", "NSE:ONGC", "NSE:TATAPOWER",
    "NSE:SUZLON", "NSE:BEL", "NSE:HAL", "NSE:RVNL", "NSE:TATASTEEL",
    "NSE:SBIN", "NSE:TATAMOTORS", "NSE:HCLTECH", "NSE:WIPRO"
]

async def _kite_price_poller():
    """
    Poll Kite /quote API every 5 seconds and push prices to WebSocket clients.
    Uses the same session token that mcp-remote establishes via Kite MCP login.
    Falls back gracefully if Kite session is not active.
    """
    logger.info("Kite price poller started")
    while True:
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                # Try Kite quote endpoint - session token handled by mcp-remote proxy
                resp = await client.get(
                    "https://api.kite.trade/quote",
                    params={"i": WATCHLIST_SYMBOLS},
                    headers={"X-Kite-Version": "3"}
                )
                if resp.status_code == 200:
                    data = resp.json().get("data", {})
                    for symbol_key, quote in data.items():
                        ltp = quote.get("last_price", 0)
                        prev_close = quote.get("ohlc", {}).get("close", ltp)
                        change_pct = ((ltp - prev_close) / prev_close * 100) if prev_close else 0
                        short_sym = symbol_key.split(":")[1] if ":" in symbol_key else symbol_key
                        dev_state.prices[short_sym] = ltp
                        await ws_manager.broadcast_tick(short_sym, ltp, change_pct)
                        
                        # Update LTP in holdings if match found
                        for hold in dev_state.holdings:
                            if hold["symbol"] == short_sym:
                                hold["ltp"] = ltp
                                hold["pnl"] = (ltp - hold["avg_price"]) * hold["qty"]
                                hold["pnl_pct"] = (ltp - hold["avg_price"]) / hold["avg_price"] * 100
        except Exception as e:
            logger.debug("Kite poller tick failed (session may be inactive)", error=str(e))
        await asyncio.sleep(5)

@app.post("/angel/login")
async def angel_login(request: Request):
    """
    Authenticate Angel SmartAPI for live data feed.
    Body: {api_key, client_code, password, totp_secret}
    Normally not needed: with ANGEL_* set in .env the backend logs in at startup and
    every morning by itself (app/services/data_ingestion/angel_session.py).
    """
    body = await request.json()
    try:
        creds = AngelCredentials(
            api_key=body["api_key"], client_code=body["client_code"],
            pin=body["password"], totp_secret=body["totp_secret"],
        )
    except KeyError as e:
        raise HTTPException(status_code=422, detail=f"missing field: {e.args[0]}")
    if not await angel_session.login(creds):
        return {"status": "error", "message": angel_session.last_error or "Angel authentication failed"}
    return {
        "status": "ok",
        "message": "Angel SmartAPI connected. WebSocket live.",
        "subscribed": angel_feed._subscribed_symbols,
    }


@app.post("/angel/subscribe")
async def angel_subscribe(request: Request):
    """Add more symbols to the Angel live feed (e.g. when a new trade opens)."""
    body = await request.json()
    symbols = body.get("symbols", [])
    await angel_feed.subscribe(symbols)
    return {"status": "ok", "added": symbols}


@app.get("/angel/status")
async def angel_status():
    return {
        "authenticated": dev_state.angel_authenticated,
        "ws_connected": angel_feed.is_connected,
        "client_code": dev_state.angel_client_code,
        "subscribed_symbols": angel_feed._subscribed_symbols,
        "monitored_trades": len(dev_state.monitored_trades),
    }


@app.post("/kite/token")
async def set_kite_token(request: Request):
    """Inject Kite API key + access token at runtime (after MCP login)."""
    body = await request.json()
    dev_state.kite_api_key = body.get("api_key")
    dev_state.kite_access_token = body.get("access_token")
    logger.info("Kite token injected", api_key=dev_state.kite_api_key[:8] + "..." if dev_state.kite_api_key else None)
    if not settings.LIVE_TRADING_ENABLED:
        return {"status": "ok", "message": "Kite token stored, but LIVE_TRADING_ENABLED is false: no real orders will be placed."}
    return {"status": "ok", "message": "Kite token set. Position monitor will use real orders."}


@app.post("/position/open")
async def open_position(request: Request):
    """
    Register a live trade for tick-level SL/Target monitoring.
    Body: {trade_id, symbol, qty, entry, sl, target, side, order_tag, exchange, product}
    side BUY needs sl < entry < target; side SELL needs target < entry < sl.
    """
    _refuse_if_halted()
    body = await request.json()
    try:
        register_trade(
            trade_id=body.get("trade_id", str(uuid.uuid4())[:8]),
            symbol=body["symbol"],
            qty=int(body["qty"]),
            entry=float(body["entry"]),
            sl=float(body["sl"]),
            target=float(body["target"]),
            side=str(body.get("side", "BUY")),
            order_tag=body.get("order_tag", ""),
            exchange=body.get("exchange", "NSE"),
            product=body.get("product", "MIS"),
        )
    except KeyError as e:
        raise HTTPException(status_code=422, detail=f"missing field: {e.args[0]}")
    except (TypeError, ValueError) as e:  # TradeRegistrationError is a ValueError
        raise HTTPException(status_code=422, detail=str(e))
    monitored = len(dev_state.monitored_trades)
    logger.info("Position registered", symbol=body["symbol"], monitored_count=monitored)
    return {"status": "ok", "symbol": body["symbol"], "monitored_count": monitored}


@app.post("/position/close")
async def close_position(request: Request):
    """Manually deregister a trade from monitoring (e.g. after manual exit)."""
    body = await request.json()
    symbol = body.get("symbol")
    deregister_trade(symbol)
    return {"status": "ok", "symbol": symbol, "monitored_count": len(dev_state.monitored_trades)}


@app.get("/position/monitored")
async def get_monitored():
    """List all trades currently under tick-level monitoring."""
    return {"trades": list(dev_state.monitored_trades.values()), "count": len(dev_state.monitored_trades)}


@app.on_event("shutdown")
async def shutdown_event():
    await nse_data.aclose()


@app.on_event("startup")
async def startup_event():
    logger.info("Starting APEX Trading Terminal — DEV MODE (no DB/Redis/Kafka)")
    asyncio.create_task(ws_manager.start_redis_listener())
    asyncio.create_task(_kite_price_poller())
    asyncio.create_task(start_kite_tick_poller(interval_seconds=1.0))
    asyncio.create_task(angel_session.run_forever())  # no-op unless ANGEL_* are set in .env
    asyncio.create_task(trading_runtime.autostart_forever())  # paper trading once Angel is live
    await asyncio.sleep(2)
    await ws_manager.broadcast_portfolio(
        dev_state.equity,
        dev_state.daily_pnl,
        dev_state.positions,
        dev_state.holdings
    )


# Serve the built dashboard (apex-terminal/dist, from `python algosharp.py setup`) on the same port.
# Mounted last so every API route above takes precedence.
_DIST = pathlib.Path(__file__).resolve().parents[2] / "apex-terminal" / "dist"
if _DIST.is_dir():
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory=str(_DIST), html=True), name="dashboard")
