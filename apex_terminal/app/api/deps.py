from typing import AsyncGenerator, Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from app.core.config import settings

reusable_oauth2 = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_STR}/auth/login", auto_error=False)

async def get_db():
    # DEV_MODE: no database
    yield None

async def get_current_user(token: Optional[str] = Depends(reusable_oauth2)):
    # DEV_MODE: allow all requests unauthenticated
    return {"id": "dev", "email": "dev@algosharp.local", "is_active": True}

async def get_current_active_user(current_user=Depends(get_current_user)):
    return current_user
