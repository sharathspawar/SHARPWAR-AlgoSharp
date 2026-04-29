import pytest
from httpx import AsyncClient
from unittest.mock import AsyncMock, patch

@pytest.mark.asyncio
async def test_ai_providers_list(async_client: AsyncClient):
    response = await async_client.get("/api/v1/ai/providers")
    assert response.status_code == 200
    data = response.json()
    assert "providers" in data
    assert any(p["id"] == "gemini" for p in data["providers"])
    assert any(p["id"] == "free" for p in data["providers"])

@pytest.mark.asyncio
async def test_ai_chat_gemini_mock(async_client: AsyncClient):
    # Mock the GeminiAgent's chat method
    mock_response = AsyncMock()
    mock_response.text = "I recommend buying Reliance based on current VWAP."
    
    with patch('app.services.ai.gemini.genai.GenerativeModel') as mock_model:
        # Mock the send_message_async return value
        mock_chat = AsyncMock()
        mock_chat.send_message_async.return_value = mock_response
        mock_model.return_value.start_chat.return_value = mock_chat
        
        response = await async_client.post(
            "/api/v1/ai/chat",
            json={"message": "What should I trade today?"},
            headers={
                "X-AI-Provider": "gemini",
                "X-AI-API-Key": "fake-key"
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "response" in data
        assert "Reliance" in data["response"]

@pytest.mark.asyncio
async def test_ai_chat_free_fallback_mock(async_client: AsyncClient):
    # Mock the FreeAgent's chat method
    mock_response = AsyncMock()
    mock_response.choices = [AsyncMock()]
    mock_response.choices[0].message.content = "Here is your free AI advice."
    
    with patch('app.services.ai.free_agent.AsyncClient') as mock_client:
        # Mock the completions create return value
        mock_chat = AsyncMock()
        mock_chat.create.return_value = mock_response
        mock_client.return_value.chat.completions = mock_chat
        
        # We request openai but don't provide a key, it should fallback to free
        response = await async_client.post(
            "/api/v1/ai/chat",
            json={"message": "Help me!"},
            headers={
                "X-AI-Provider": "openai"
                # Intentionally omitting X-AI-API-Key
            }
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "response" in data
        assert "free AI advice" in data["response"]
