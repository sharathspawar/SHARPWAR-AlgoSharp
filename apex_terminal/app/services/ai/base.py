from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from app.schemas.ai.chat import ChatMessage, ChatResponse

class AIAgent(ABC):
    @abstractmethod
    async def chat(self, message: str, history: List[ChatMessage], tools: List[Dict[str, Any]]) -> ChatResponse:
        """Send a message to the AI and get a response with optional tool calls."""
        pass

# Define Tools for the AI (OpenAPI-like structure used by most providers)
APEX_TOOLS = [
    {
        "name": "get_current_price",
        "description": "Get the real-time price of a trading symbol",
        "parameters": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string", "description": "Symbol like RELIANCE.NSE or BTC.BINANCE"}
            },
            "required": ["symbol"]
        }
    },
    {
        "name": "place_order",
        "description": "Place a trade order in the terminal",
        "parameters": {
            "type": "object",
            "properties": {
                "symbol": {"type": "string"},
                "action": {"type": "string", "enum": ["BUY", "SELL"]},
                "quantity": {"type": "number"},
                "order_type": {"type": "string", "enum": ["MARKET", "LIMIT"]},
                "price": {"type": "number"}
            },
            "required": ["symbol", "action", "quantity", "order_type"]
        }
    },
    {
        "name": "get_portfolio_summary",
        "description": "Get current capital, P&L and risk metrics",
        "parameters": {"type": "object", "properties": {}}
    }
]
