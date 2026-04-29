import pytest
from unittest.mock import MagicMock, patch
from decimal import Decimal
from app.models.order import Order, TransactionType, OrderType
from app.services.oms.zerodha import ZerodhaConnector

@pytest.mark.asyncio
async def test_zerodha_place_order_mock():
    # Mock KiteConnect
    mock_kite = MagicMock()
    mock_kite.place_order.return_value = "12345"
    mock_kite.VARIETY_REGULAR = "regular"
    mock_kite.TRANSACTION_TYPE_BUY = "BUY"
    mock_kite.PRODUCT_MIS = "MIS"
    mock_kite.ORDER_TYPE_MARKET = "MARKET"

    with patch('app.services.oms.zerodha.KiteConnect', return_value=mock_kite):
        connector = ZerodhaConnector(api_key="fake", access_token="fake")
        
        order = Order(
            symbol="SBIN",
            exchange="NSE",
            transaction_type=TransactionType.BUY,
            order_type=OrderType.MARKET,
            quantity=100,
            tag="test"
        )
        
        order_id = await connector.place_order(order)
        assert order_id == "12345"
        mock_kite.place_order.assert_called_once()

@pytest.mark.asyncio
async def test_zerodha_get_status_mapping():
    mock_kite = MagicMock()
    mock_kite.order_history.return_value = [{"status": "COMPLETE", "filled_quantity": 100, "average_price": 500.5}]
    
    with patch('app.services.oms.zerodha.KiteConnect', return_value=mock_kite):
        connector = ZerodhaConnector(api_key="fake", access_token="fake")
        status = await connector.get_order_status("12345")
        
        assert status["status"] == "FILLED"
        assert status["average_price"] == 500.5
