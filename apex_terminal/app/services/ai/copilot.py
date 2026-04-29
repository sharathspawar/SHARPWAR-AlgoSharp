from typing import Optional, List, Dict, Any
from app.schemas.ai.chat import ChatRequest, ChatResponse, ChatMessage, AISettings
from app.services.ai.base import AIAgent, APEX_TOOLS
from app.services.ai.gemini import GeminiAgent
from app.services.ai.openai import OpenAIAgent
from app.services.ai.free_agent import FreeAgent
import structlog

logger = structlog.get_logger()

class AICopilotService:
    def __init__(self, settings: AISettings):
        self.settings = settings
        self.agent: AIAgent = self._init_agent()

    def _init_agent(self) -> AIAgent:
        if self.settings.provider == "free" or not self.settings.api_key:
            logger.info("Initializing Free AI Agent (g4f)")
            return FreeAgent(self.settings.model_name or "gpt-3.5-turbo")
        elif self.settings.provider == "gemini":
            return GeminiAgent(self.settings.api_key, self.settings.model_name or "gemini-1.5-pro")
        elif self.settings.provider == "openai":
            return OpenAIAgent(self.settings.api_key, self.settings.model_name or "gpt-4-turbo")
        else:
            raise ValueError(f"Unsupported AI provider: {self.settings.provider}")

    async def get_response(self, request: ChatRequest) -> ChatResponse:
        logger.info("AI Chat Request", provider=self.settings.provider, message=request.message)
        
        # In a real system, we'd add terminal context to the prompt
        # context_prompt = f"Terminal Context: {request.context}"
        
        response = await self.agent.chat(
            message=request.message,
            history=request.history,
            tools=APEX_TOOLS
        )
        
        return response
