from openai import AsyncOpenAI
from typing import List, Dict, Any
from app.services.ai.base import AIAgent
from app.schemas.ai.chat import ChatMessage, ChatResponse

class OpenAIAgent(AIAgent):
    def __init__(self, api_key: str, model_name: str = "gpt-4-turbo"):
        self.client = AsyncOpenAI(api_key=api_key)
        self.model = model_name

    async def chat(self, message: str, history: List[ChatMessage], tools: List[Dict[str, Any]]) -> ChatResponse:
        messages = [{"role": m.role, "content": m.content} for m in history]
        messages.append({"role": "user", "content": message})
        
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            # tools=[{"type": "function", "function": t} for t in tools] if tools else None
        )
        
        return ChatResponse(
            response=response.choices[0].message.content,
            tool_calls=None
        )
