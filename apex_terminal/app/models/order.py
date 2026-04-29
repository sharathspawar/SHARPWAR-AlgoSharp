import uuid
from sqlalchemy import Column, String, Numeric, DateTime, Enum, Boolean, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from app.db.base_class import Base
import enum

class OrderStatus(str, enum.Enum):
    PENDING = "PENDING"
    OPEN = "OPEN"
    FILLED = "FILLED"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    CANCELLED = "CANCELLED"
    REJECTED = "REJECTED"

class OrderType(str, enum.Enum):
    MARKET = "MARKET"
    LIMIT = "LIMIT"
    SL = "SL"
    SL_MARKET = "SL_MARKET"

class TransactionType(str, enum.Enum):
    BUY = "BUY"
    SELL = "SELL"

class Order(Base):
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    client_order_id = Column(String, unique=True, index=True, nullable=False)
    broker_order_id = Column(String, index=True, nullable=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("user.id"), nullable=False)
    
    symbol = Column(String, nullable=False, index=True)
    exchange = Column(String, nullable=False)
    order_type = Column(Enum(OrderType), nullable=False)
    transaction_type = Column(Enum(TransactionType), nullable=False)
    
    quantity = Column(Numeric(precision=16, scale=4), nullable=False)
    filled_quantity = Column(Numeric(precision=16, scale=4), default=0)
    price = Column(Numeric(precision=16, scale=4), nullable=True)
    average_price = Column(Numeric(precision=16, scale=4), default=0)
    
    status = Column(Enum(OrderStatus), default=OrderStatus.PENDING, index=True)
    is_manual = Column(Boolean, default=True)
    strategy_id = Column(String, nullable=True)
    
    tag = Column(String, nullable=True)
