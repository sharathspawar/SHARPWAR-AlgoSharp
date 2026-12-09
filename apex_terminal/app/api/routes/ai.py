from fastapi import APIRouter, Depends, HTTPException, Header
from typing import Any, Optional
from app.schemas.ai.chat import ChatRequest, ChatResponse, AISettings
from app.services.ai.copilot import AICopilotService, AIProviderUnavailable
from app.api import deps
import structlog

logger = structlog.get_logger()
router = APIRouter()

@router.post("/chat", response_model=ChatResponse)
async def ai_chat(
    request: ChatRequest,
    # User provides their preferred agent and API key in headers or body
    # For this implementation, we expect provider and api_key in a custom header
    x_ai_provider: str = Header("free"),
    x_ai_api_key: Optional[str] = Header(None),
    x_ai_model: Optional[str] = Header(None),
) -> Any:
    """
    Chat with the AI Copilot using the user's preferred agent or a free fallback.
    """
    # If a premium provider is requested but no key is provided, gracefully fallback to free
    if x_ai_provider != "free" and not x_ai_api_key:
        logger.warning("Premium provider requested without API key, falling back to free provider", requested_provider=x_ai_provider)
        x_ai_provider = "free"
    
    settings = AISettings(
        provider=x_ai_provider,
        api_key=x_ai_api_key,
        model_name=x_ai_model
    )
    
    try:
        service = AICopilotService(settings)
        return await service.get_response(request)
    except AIProviderUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.error("AI Copilot Error", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/providers")
async def get_supported_providers():
    """Returns the list of supported AI providers."""
    return {
        "providers": [
            {"id": "free", "name": "Unlimited Free AI (Auto-Routed)", "models": ["gpt-3.5-turbo", "gpt-4", "llama-3"]},
            {"id": "gemini", "name": "Google Gemini (Pro)", "models": ["gemini-1.5-pro", "gemini-1.5-flash"]},
            {"id": "openai", "name": "OpenAI GPT (Pro)", "models": ["gpt-4-turbo", "gpt-4o", "gpt-3.5-turbo"]},
            {"id": "anthropic", "name": "Anthropic Claude (Pro)", "models": ["claude-3-opus", "claude-3-sonnet"]}
        ]
    }
