from pydantic import BaseModel, Field
from typing import Optional, List, Literal, Dict, Any

class AISettings(BaseModel):
    provider: Literal["free", "gemini", "openai", "anthropic"] = "free"
    api_key: Optional[str] = None
    model_name: Optional[str] = None # e.g. "gemini-1.5-pro", "gpt-4-turbo", "claude-3-opus"

class ChatMessage(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str

class ChatRequest(BaseModel):
    message: str
    history: List[ChatMessage] = []
    context: Optional[Dict[str, Any]] = None

class ChatResponse(BaseModel):
    response: str
    tool_calls: Optional[List[Dict[str, Any]]] = None
