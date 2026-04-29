from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
import uuid
from app.services.websocket_manager import ws_manager
from app.api import deps
import json
import structlog

logger = structlog.get_logger()
router = APIRouter()

@router.websocket("/market")
async def websocket_market(
    websocket: WebSocket,
    # In production, we'd validate the JWT here
    # token: str = Query(...)
):
    client_id = str(uuid.uuid4())
    await ws_manager.connect(client_id, websocket)
    
    try:
        while True:
            # Handle incoming client messages (e.g. subscribe/unsubscribe)
            data = await websocket.receive_text()
            message = json.loads(data)
            msg_type = message.get("type")
            
            if msg_type == "subscribe":
                symbols = message.get("symbols", [])
                await ws_manager.subscribe(client_id, symbols)
            elif msg_type == "unsubscribe":
                symbols = message.get("symbols", [])
                await ws_manager.unsubscribe(client_id, symbols)
            elif msg_type == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
                
    except WebSocketDisconnect:
        await ws_manager.disconnect(client_id)
    except Exception as e:
        logger.error("WebSocket error", client_id=client_id, error=str(e))
        await ws_manager.disconnect(client_id)
