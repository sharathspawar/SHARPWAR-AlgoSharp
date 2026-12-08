from typing import List, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import uuid

from app import models, schemas
from app.api import deps
from app.services.oms.paper_trade import PaperTradeConnector
from app.core.dev_state import dev_state

router = APIRouter()

@router.post("/", response_model=schemas.order.OrderSchema)
async def place_order(
    *,
    db: AsyncSession = Depends(deps.get_db),
    order_in: schemas.order.OrderCreate,
    current_user: models.User = Depends(deps.get_current_active_user),
) -> Any:
    """
    Place a new order.
    """
    if dev_state.trading_halted:
        raise HTTPException(status_code=423, detail=f"Trading halted ({dev_state.halt_reason})")
    client_order_id = f"APEX-{uuid.uuid4().hex[:12]}"
    
    order = models.order.Order(
        **order_in.model_dump(),
        client_order_id=client_order_id,
        user_id=current_user.id,
        status=models.order.OrderStatus.PENDING
    )
    
    # Use PaperTradeConnector by default for now
    connector = PaperTradeConnector()
    try:
        broker_order_id = await connector.place_order(order)
        order.broker_order_id = broker_order_id
        order.status = models.order.OrderStatus.OPEN
        
        db.add(order)
        await db.commit()
        await db.refresh(order)
        return order
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"Order placement failed: {str(e)}")

@router.get("/", response_model=List[schemas.order.OrderSchema])
async def get_orders(
    db: AsyncSession = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_user),
    skip: int = 0,
    limit: int = 100,
) -> Any:
    """
    Retrieve all orders for current user.
    """
    query = select(models.order.Order).where(models.order.Order.user_id == current_user.id).offset(skip).limit(limit)
    result = await db.execute(query)
    return result.scalars().all()

@router.get("/{order_id}", response_model=schemas.order.OrderSchema)
async def get_order(
    order_id: uuid.UUID,
    db: AsyncSession = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_user),
) -> Any:
    """
    Get order by ID.
    """
    query = select(models.order.Order).where(
        models.order.Order.id == order_id, 
        models.order.Order.user_id == current_user.id
    )
    result = await db.execute(query)
    order = result.scalars().first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order
