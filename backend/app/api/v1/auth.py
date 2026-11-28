"""Authentication API routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import CurrentUser
from app.schemas.auth import LoginRequest, LoginResponse, UserResponse
from app.schemas.common import SuccessResponse
from app.services.auth_service import authenticate_user, get_profile

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=SuccessResponse[LoginResponse])
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    client_ip = request.client.host if request.client else "unknown"
    result = authenticate_user(db, str(payload.email), payload.password, client_ip=client_ip)
    return {"data": result}


@router.get("/me", response_model=SuccessResponse[UserResponse])
def me(current_user: CurrentUser, db: Session = Depends(get_db)):
    user = get_profile(db, current_user["id"])
    return {"data": user}
