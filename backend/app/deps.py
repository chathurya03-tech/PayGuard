"""FastAPI dependencies."""
from __future__ import annotations

import logging
from typing import Annotated

import jwt
from fastapi import Depends, Header, Request

from app.config import Settings, get_settings
from app.db import get_db
from app.errors import ForbiddenError, UnauthenticatedError
from app.security import decode_access_token

logger = logging.getLogger(__name__)


def get_current_user(
    authorization: Annotated[str | None, Header()] = None,
) -> dict:
    """Extract and validate the current user from the JWT token."""
    if not authorization or not authorization.startswith("Bearer "):
        raise UnauthenticatedError()
    token = authorization[7:]
    try:
        payload = decode_access_token(token)
    except jwt.ExpiredSignatureError:
        raise UnauthenticatedError("Token has expired")
    except jwt.InvalidTokenError:
        raise UnauthenticatedError("Invalid token")

    user_id = payload.get("sub")
    if not user_id:
        raise UnauthenticatedError("Invalid token payload")

    return {
        "id": int(user_id),
        "email": payload.get("email", ""),
        "role": payload.get("role", ""),
        "full_name": payload.get("full_name", ""),
    }


def require_role(*roles: str):
    """Create a dependency that requires the user to have one of the specified roles."""
    def checker(current_user: dict = Depends(get_current_user)) -> dict:
        if current_user["role"] not in roles:
            raise ForbiddenError(f"Requires role: {', '.join(roles)}")
        return current_user
    return checker


CurrentUser = Annotated[dict, Depends(get_current_user)]
ApproverUser = Annotated[dict, Depends(require_role("approver"))]
