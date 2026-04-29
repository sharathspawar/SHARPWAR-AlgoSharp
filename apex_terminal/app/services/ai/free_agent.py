from typing import List, Dict, Any
from app.services.ai.base import AIAgent
from app.schemas.ai.chat import ChatMessage, ChatResponse
import g4f
from g4f.client import AsyncClient
import structlog

logger = structlog.get_logger()

class FreeAgent(AIAgent):
    def __init__(self, model_name: str = "gpt-3.5-turbo"):
        self.client = AsyncClient()
        self.model = model_name

    async def chat(self, message: str, history: List[ChatMessage], tools: List[Dict[str, Any]]) -> ChatResponse:
        messages = [{"role": m.role, "content": m.content} for m in history]
        messages.append({"role": "user", "content": message})
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
            )
            # Some providers in g4f might not return full objects depending on the model, 
            # so we ensure safe extraction
            content = response.choices[0].message.content if hasattr(response, 'choices') else str(response)
            
            return ChatResponse(
                response=content,
                tool_calls=None
            )
        except Exception as e:
            logger.error("FreeAgent Error", error=str(e), model=self.model)
            return ChatResponse(
                response="I'm sorry, the free AI provider network is currently busy or unavailable. Please try again later or configure your own premium API key (e.g. Gemini, OpenAI) in settings for guaranteed access.",
                tool_calls=None
            )
