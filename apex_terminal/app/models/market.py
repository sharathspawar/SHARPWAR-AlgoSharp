from sqlalchemy import Column, String, Numeric, BigInteger, DateTime, Index
from app.db.base_class import Base
from sqlalchemy.dialects.postgresql import TIMESTAMP

class OHLCV(Base):
    __tablename__ = "ohlcv_1m"

    symbol = Column(String, primary_key=True, index=True)
    timestamp = Column(DateTime, primary_key=True, index=True)
    open = Column(Numeric(precision=16, scale=4), nullable=False)
    high = Column(Numeric(precision=16, scale=4), nullable=False)
    low = Column(Numeric(precision=16, scale=4), nullable=False)
    close = Column(Numeric(precision=16, scale=4), nullable=False)
    volume = Column(BigInteger, nullable=False)
    oi = Column(BigInteger, nullable=True)

    # Note: TimescaleDB hypertable creation would be handled in a migration or startup script
    # SELECT create_hypertable('ohlcv_1m', 'timestamp');
