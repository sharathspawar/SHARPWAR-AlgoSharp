# GEMINI — END-TO-END DASHBOARD BUILD MISSION

You are building a live trading dashboard. Two codebases already exist. Your job is to
wire them together, fix the gaps, and get a running system.

Do NOT ask for confirmation between phases. Execute each phase fully. Report progress at
the end of each phase. Fix any errors you encounter before moving on.

---

## PROJECT LOCATIONS

- **Backend (Python/FastAPI)** : `/home/probots/Documents/github/SHARPWAR-AlgoSharp/apex_terminal/`
- **Frontend (React/Vite)**    : `/home/probots/Documents/github/SHARPWAR-AlgoSharp/apex-terminal/`
- **Node/npx binary**          : `/home/probots/.nvm/versions/node/v24.11.0/bin/npx`
- **Python**                   : use `python3` or `python3.11`

---

## KNOWN PROBLEMS TO FIX

1. Backend requires PostgreSQL + Redis + Kafka — none are running. Backend cannot start.
2. WebSocket path mismatch: frontend connects to `ws://127.0.0.1:8000/ws` but backend
   registers at `/api/v1/ws/market`.
3. Frontend API calls go to `http://localhost:8000/order/place` and
   `http://localhost:8000/order/killall` — backend has no such routes.
4. No Kite price data is flowing into the dashboard.
5. Gemini's trades (via Kite MCP) are invisible to the dashboard — no bridge exists.

---

## PHASE 1 — Make the backend start without PostgreSQL / Redis / Kafka

### 1A. Add DEV_MODE to config

Edit `apex_terminal/app/core/config.py`.
Add this field to the Settings class:
```python
DEV_MODE: bool = os.getenv("DEV_MODE", "true").lower() == "true"
```

### 1B. Create in-memory state store

Create file `apex_terminal/app/core/dev_state.py`:
```python
from decimal import Decimal
from typing import Dict, List, Any

class DevState:
    def __init__(self):
        self.prices: Dict[str, float] = {}
        self.positions: List[Dict] = []
        self.orders: List[Dict] = []
        self.equity: float = 9986.30
        self.daily_pnl: float = 0.0
        self.trade_events: List[Dict] = []

dev_state = DevState()
```

### 1C. Rewrite the WebSocket manager to work without Redis

Replace `apex_terminal/app/services/websocket_manager.py` entirely with a version that
uses direct in-memory broadcast instead of Redis pubsub. It must:
- Accept WebSocket connections and store them in a dict
- Have a `broadcast_to_all(message: dict)` async method
- Have `broadcast_tick(symbol, price, change_pct)` async method
- Have `broadcast_portfolio(equity, daily_pnl, positions)` async method
- Have `broadcast_trade_event(event: dict)` async method
- Have `start_redis_listener()` that is a no-op (just logs "DEV_MODE: Redis listener skipped")
- Remove all Redis imports and logic

### 1D. Rewrite deps.py to not require DB

Replace `apex_terminal/app/api/deps.py` entirely with:
```python
from typing import AsyncGenerator, Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from app.core.config import settings

reusable_oauth2 = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_STR}/auth/login", auto_error=False)

async def get_db():
    # DEV_MODE: no database
    yield None

async def get_current_user(token: Optional[str] = Depends(reusable_oauth2)):
    # DEV_MODE: allow all requests unauthenticated
    return {"id": "dev", "email": "dev@algosharp.local", "is_active": True}

async def get_current_active_user(current_user=Depends(get_current_user)):
    return current_user
```

### 1E. Fix main.py

In `apex_terminal/app/main.py`, update the startup event to:
```python
@app.on_event("startup")
async def startup_event():
    logger.info("Starting APEX Trading Terminal — DEV MODE (no DB/Redis/Kafka)")
    asyncio.create_task(ws_manager.start_redis_listener())
    asyncio.create_task(_kite_price_poller())
```

Add the `_kite_price_poller` function to main.py (see Phase 2).

Also add a direct `/ws` WebSocket route to main.py (NOT under the /api/v1 prefix):
```python
from fastapi import WebSocket, WebSocketDisconnect
import uuid

@app.websocket("/ws")
async def websocket_root(websocket: WebSocket):
    client_id = str(uuid.uuid4())
    await ws_manager.connect(client_id, websocket)
    try:
        while True:
            data = await websocket.receive_text()
            import json
            try:
                msg = json.loads(data)
                if msg.get("type") == "ping":
                    await websocket.send_text(json.dumps({"type": "pong"}))
            except Exception:
                pass
    except WebSocketDisconnect:
        await ws_manager.disconnect(client_id)
```

Also add these direct API endpoints to main.py for the frontend:
```python
from fastapi import Request
from app.core.dev_state import dev_state
import json, time

@app.post("/order/place")
async def place_order_direct(request: Request):
    body = await request.json()
    import uuid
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
async def kill_all():
    dev_state.positions.clear()
    await ws_manager.broadcast_portfolio(dev_state.equity, dev_state.daily_pnl, [])
    return {"message": "All positions squared off (DEV MODE)"}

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
        dev_state.positions
    )
    return {"status": "ok"}

@app.get("/state")
async def get_state():
    return {
        "equity": dev_state.equity,
        "daily_pnl": dev_state.daily_pnl,
        "positions": dev_state.positions,
        "orders": dev_state.orders[-20:],
        "trade_events": dev_state.trade_events[-10:],
        "prices": dev_state.prices
    }
```

---

## PHASE 2 — Kite price poller (backend background task)

Add this to `apex_terminal/app/main.py`.
This polls the Kite API every 5 seconds and broadcasts prices to all dashboard clients.

```python
import httpx
import asyncio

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
    from app.core.dev_state import dev_state
    logger.info("Kite price poller started")
    while True:
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                symbols_param = ",".join(WATCHLIST_SYMBOLS)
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
        except Exception as e:
            logger.debug("Kite poller tick failed (session may be inactive)", error=str(e))
        await asyncio.sleep(5)
```

**Note on Kite auth for the poller**: The poller uses the Kite REST API directly.
For now this will fail silently until a proper API key is configured in the .env file.
The dashboard will still work — prices just won't update until the session is wired.
The Gemini trade bridge (Phase 4) is the primary data path.

---

## PHASE 3 — Fix the frontend WebSocket to handle all message types

The WebSocket hook at `apex-terminal/src/hooks/useWebSocket.ts` already connects to
`ws://127.0.0.1:8000/ws`. It handles `PORTFOLIO` and `LOG` and `MARKET` types.

Update `useWebSocket.ts` to also handle:
- `type: "TICK"` → call `setMarketUpdate({ symbol, price, time: Date.now() })`
- `type: "ORDER"` → call `addLog("ORDER: " + JSON.stringify(payload))`
- `type: "TRADE_EVENT"` → call `addLog("TRADE: " + payload.action + " " + payload.symbol + " @ " + payload.price)` and update equity/pnl if present
- `type: "pong"` → ignore silently

Also add a heartbeat ping to the WebSocket hook. Every 30 seconds, if socket is open,
send `{"type": "ping"}`.

Update `apex-terminal/src/store/useTerminalStore.ts`:
- Add `tradeLog: Array<{time: string, symbol: string, action: string, price: number, pnl: number}>` field
- Add `addTradeEvent(event: any)` action
- In the store initial state, set `equity: 9986.30`

---

## PHASE 4 — Update GEMINI.md with the trade bridge

After every trade execution in a Gemini trading session, Gemini must POST to the backend
so the dashboard updates in real-time.

Open `/home/probots/.gemini/GEMINI.md`.
Find the section `## MONITORING LOOP (after entry)`.
Add this step after the existing monitoring steps:

```
8. After every order placement (BUY or SELL), POST to the dashboard:
   Use shell command or httpx to call:
   curl -s -X POST http://localhost:8000/trade-event \
     -H "Content-Type: application/json" \
     -d '{"action":"[BUY/SELL]","symbol":"[SYMBOL]","price":[PRICE],"qty":[QTY],"pnl":[PNL_OR_0],"strategy":"AlgoSharp"}'
   
   This keeps the dashboard live. Do this EVERY time a Kite MCP order is placed.
```

Also find `## HARD RULES — NEVER BREAK THESE` and add:
```
9. After every trade, POST to http://localhost:8000/trade-event — dashboard must stay live.
```

---

## PHASE 5 — Install dependencies and start both servers

### Backend
```bash
cd /home/probots/Documents/github/SHARPWAR-AlgoSharp/apex_terminal
pip install -r requirements.txt --quiet
DEV_MODE=true python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Run the backend in the background. Verify it starts with no import errors.
Hit `http://localhost:8000/health` — must return `{"status": "ok"}`.
Hit `http://localhost:8000/state` — must return the dev state JSON.

### Frontend
```bash
cd /home/probots/Documents/github/SHARPWAR-AlgoSharp/apex-terminal
/home/probots/.nvm/versions/node/v24.11.0/bin/npm install --silent
/home/probots/.nvm/versions/node/v24.11.0/bin/npm run dev
```

Run the frontend in the background. It will start on `http://localhost:5173`.

---

## PHASE 6 — Verify end-to-end

1. Open `http://localhost:5173` in the browser (tell Sharath to open this).
2. The top bar should show "CONNECTED" (green Wifi icon).
3. Run this test command to simulate a Gemini trade event:
   ```bash
   curl -s -X POST http://localhost:8000/trade-event \
     -H "Content-Type: application/json" \
     -d '{"action":"BUY","symbol":"ATHERENERG","price":924.50,"qty":5,"pnl":0,"strategy":"AlgoSharp-Test"}'
   ```
4. The dashboard log panel should show the trade event immediately.
5. Report: "Dashboard is live at http://localhost:5173. WebSocket connected. Trade events flowing."

---

## PHASE 7 — Fix any errors encountered

If any phase fails:
- Read the full error message
- Fix the root cause (do NOT skip or comment out the failing code)
- Re-run from the failed step
- Do not proceed to the next phase until the current one passes

Common errors to watch for:
- `ImportError` on sqlalchemy/asyncpg → these imports are in DB session files. If they fail at startup, guard them with `if not settings.DEV_MODE:` or lazy-import inside functions.
- `ModuleNotFoundError` on confluent_kafka → add `try/except ImportError` around Kafka imports
- TypeScript compile errors in frontend → fix type errors, don't add `// @ts-ignore`
- Port already in use → kill existing processes with `fuser -k 8000/tcp` or `fuser -k 5173/tcp`

---

## DELIVERABLES

When complete, report:
```
MISSION COMPLETE
────────────────────────────────────────
Backend:   http://localhost:8000        [RUNNING / FAILED]
Frontend:  http://localhost:5173        [RUNNING / FAILED]
WebSocket: ws://localhost:8000/ws       [CONNECTED / FAILED]
Kite poll: background task              [RUNNING / FAILED]
Trade bridge: /trade-event endpoint     [WORKING / FAILED]
GEMINI.md: updated with trade bridge    [DONE / FAILED]

Test trade event result: [paste the curl response]
────────────────────────────────────────
Open http://localhost:5173 to see the live dashboard.
```

---

## CONSTRAINTS
- Do NOT set up PostgreSQL, Redis, or Kafka — dev mode only
- Do NOT change the game rules or trading logic in GEMINI.md
- Do NOT touch the AlgoSharp signal engine in apex_terminal/app/services/strategy/
- Do NOT touch the risk manager in apex_terminal/app/services/risk/
- Do NOT use `// @ts-ignore` or `# type: ignore` to silence errors — fix them properly
- Keep all changes minimal — only touch files needed to make the connection work
