from typing import Optional, List, Dict, Any
from app.schemas.ai.chat import ChatRequest, ChatResponse, ChatMessage, AISettings
from app.services.ai.base import AIAgent, APEX_TOOLS
import structlog

# AI providers are optional extras (requirements-ai.txt), imported only when chosen, so the core
# app installs and starts without them.
AI_EXTRAS_HINT = "AI copilot packages are not installed: run `python algosharp.py setup --with-ai`."


class AIProviderUnavailable(RuntimeError):
    pass

logger = structlog.get_logger()

class AICopilotService:
    def __init__(self, settings: AISettings):
        self.settings = settings
        self.agent: AIAgent = self._init_agent()

    def _init_agent(self) -> AIAgent:
        try:
            if self.settings.provider == "free" or not self.settings.api_key:
                logger.info("Initializing Free AI Agent (g4f)")
                from app.services.ai.free_agent import FreeAgent
                return FreeAgent(self.settings.model_name or "gpt-3.5-turbo")
            elif self.settings.provider == "gemini":
                from app.services.ai.gemini import GeminiAgent
                return GeminiAgent(self.settings.api_key, self.settings.model_name or "gemini-1.5-pro")
            elif self.settings.provider == "openai":
                from app.services.ai.openai import OpenAIAgent
                return OpenAIAgent(self.settings.api_key, self.settings.model_name or "gpt-4-turbo")
        except ImportError as e:
            raise AIProviderUnavailable(f"{AI_EXTRAS_HINT} ({e.name} missing)") from e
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
