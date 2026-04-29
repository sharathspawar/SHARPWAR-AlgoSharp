from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Body
from fastapi.middleware.cors import CORSMiddleware
import portfolio
import logger
import executor
import asyncio
import json
import os

app = FastAPI()

# Global reference to kite instance for terminal commands
kite_instance = None

def set_kite(kite):
    global kite_instance
    kite_instance = kite

# Enable CORS for the React development server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/state")
async def get_state():
    return portfolio.load()

@app.post("/order/place")
async def place_order(data: dict = Body(...)):
    """
    Expects: {symbol, side, qty, type, price, sl}
    """
    if not kite_instance:
        return {"status": "error", "message": "Kite not initialized. Please login first."}
    
    symbol = data.get("symbol")
    side = data.get("side") # BUY or SELL
    qty = int(data.get("qty", 1))
    order_type = data.get("type", "MARKET")
    price = data.get("price")
    sl = data.get("sl")

    logger.log_info(f"TERMINAL ORDER: {side} {qty} {symbol} @ {order_type}")
    
    order_id = executor.place_order(
        kite_instance, 
        symbol, 
        side, 
        qty, 
        order_type=order_type, 
        price=price
    )
    
    if order_id:
        return {"status": "success", "order_id": order_id}
    else:
        return {"status": "error", "message": "Order placement failed"}

@app.post("/order/killall")
async def kill_all():
    if not kite_instance:
        return {"status": "error", "message": "Kite not initialized"}
    
    logger.log_info("!!! EMERGENCY KILL ALL TRIGGERED VIA TERMINAL !!!")
    executor.square_off_all(kite_instance)
    return {"status": "success", "message": "All positions squared off"}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    
    q = asyncio.Queue(maxsize=100)
    logger.connected_clients.add(q)
    
    async def monitor_portfolio():
        last_mtime = 0
        while True:
            try:
                mtime = os.path.getmtime(portfolio.STATE_FILE)
                if mtime > last_mtime:
                    last_mtime = mtime
                    state = portfolio.load()
                    await websocket.send_json({
                        "type": "PORTFOLIO",
                        "payload": state
                    })
            except Exception:
                pass
            await asyncio.sleep(1)

    portfolio_task = asyncio.create_task(monitor_portfolio())
    
    try:
        await websocket.send_json({"type": "PORTFOLIO", "payload": portfolio.load()})
        for log in logger.recent_logs:
            await websocket.send_json({"type": "LOG", "payload": log})
            
        while True:
            msg = await q.get()
            await websocket.send_json({"type": "LOG", "payload": msg})
            
    except WebSocketDisconnect:
        pass
    finally:
        portfolio_task.cancel()
        logger.connected_clients.remove(q)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
