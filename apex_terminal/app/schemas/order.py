from pydantic import BaseModel, UUID4, Field
from typing import Optional
from decimal import Decimal
from datetime import datetime
from app.models.order import OrderStatus, OrderType, TransactionType

class OrderBase(BaseModel):
    symbol: str
    exchange: str
    order_type: OrderType
    transaction_type: TransactionType
    quantity: Decimal
    price: Optional[Decimal] = None
    strategy_id: Optional[str] = None
    tag: Optional[str] = None

class OrderCreate(OrderBase):
    pass

class OrderUpdate(BaseModel):
    status: Optional[OrderStatus] = None
    filled_quantity: Optional[Decimal] = None
    average_price: Optional[Decimal] = None
    broker_order_id: Optional[str] = None

class OrderSchema(OrderBase):
    id: UUID4
    client_order_id: str
    broker_order_id: Optional[str] = None
    status: OrderStatus
    filled_quantity: Decimal
    average_price: Decimal
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
