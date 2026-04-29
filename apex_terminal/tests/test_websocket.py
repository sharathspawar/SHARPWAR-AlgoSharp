import pytest
import json
import asyncio
from fastapi.testclient import TestClient
from app.main import app
from app.services.websocket_manager import ws_manager
import redis.asyncio as redis
from app.core.config import settings

@pytest.mark.asyncio
async def test_websocket_subscription_and_delivery():
    # Note: TestClient doesn't support async websocket tests well with background tasks
    # We use a context manager approach or standard starlette test client if needed
    # For this complex setup, we'll mock parts or use a real redis if available in test env
    
    client = TestClient(app)
    with client.websocket_connect("/api/v1/ws/market") as websocket:
        # Subscribe to a symbol
        websocket.send_text(json.dumps({
            "type": "subscribe",
            "symbols": ["RELIANCE.NSE"]
        }))
        
        # We need to manually trigger a redis publish for the test
        # Since the background task is running in the app context
        r = redis.from_url(settings.REDIS_URL)
        tick_data = {
            "symbol": "RELIANCE.NSE",
            "exchange": "NSE",
            "timestamp": "2026-04-29T10:00:00",
            "ltp": 2500.50,
            "open": 2500.00,
            "high": 2505.00,
            "low": 2498.00,
            "close": 2500.00,
            "volume": 100000
        }
        
        # Small delay to ensure subscription is registered in the background task
        await asyncio.sleep(0.1)
        
        await r.publish("tick:RELIANCE.NSE", json.dumps(tick_data))
        await r.close()
        
        # Receive the message
        # In a real async test we'd await, here TestClient is sync wrapper
        resp = websocket.receive_text()
        data = json.loads(resp)
        
        assert data["type"] == "tick"
        assert data["symbol"] == "RELIANCE.NSE"
        assert data["data"]["ltp"] == 2500.50
