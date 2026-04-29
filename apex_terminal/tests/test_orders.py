import pytest
from httpx import AsyncClient
import uuid

@pytest.mark.asyncio
async def test_place_order(async_client: AsyncClient):
    # Register and login first
    await async_client.post(
        "/api/v1/auth/register",
        json={"email": "order@example.com", "password": "password123"}
    )
    login_response = await async_client.post(
        "/api/v1/auth/login",
        data={"username": "order@example.com", "password": "password123"}
    )
    token = login_response.json()["access_token"]

    order_data = {
        "symbol": "RELIANCE.NSE",
        "exchange": "NSE",
        "order_type": "MARKET",
        "transaction_type": "BUY",
        "quantity": 10,
        "tag": "test-order"
    }

    response = await async_client.post(
        "/api/v1/orders/",
        json=order_data,
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["symbol"] == "RELIANCE.NSE"
    assert data["status"] == "OPEN"
    assert "broker_order_id" in data
    assert data["broker_order_id"].startswith("PAPER-")

@pytest.mark.asyncio
async def test_get_orders(async_client: AsyncClient):
    await async_client.post(
        "/api/v1/auth/register",
        json={"email": "list@example.com", "password": "password123"}
    )
    login_response = await async_client.post(
        "/api/v1/auth/login",
        data={"username": "list@example.com", "password": "password123"}
    )
    token = login_response.json()["access_token"]

    # Place an order
    await async_client.post(
        "/api/v1/orders/",
        json={
            "symbol": "TCS.NSE",
            "exchange": "NSE",
            "order_type": "MARKET",
            "transaction_type": "SELL",
            "quantity": 5
        },
        headers={"Authorization": f"Bearer {token}"}
    )

    response = await async_client.get(
        "/api/v1/orders/",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    assert data[0]["symbol"] == "TCS.NSE"
