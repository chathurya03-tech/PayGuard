"""Authentication service with per-IP login rate limiting."""
from __future__ import annotations

import time
from collections import defaultdict, deque

from sqlalchemy.orm import Session

from app.errors import RateLimitedError, UnauthenticatedError
from app.repositories.users import get_user_by_email, get_user_by_id
from app.security import create_access_token, verify_password

# Single-process in-memory sliding window (10 attempts/min/IP)
_LOGIN_ATTEMPTS: dict[str, deque[float]] = defaultdict(deque)
_LOGIN_LIMIT_PER_MIN = 10


def _check_login_rate_limit(client_ip: str) -> None:
    now = time.monotonic()
    q = _LOGIN_ATTEMPTS[client_ip]
    while q and now - q[0] > 60.0:
        q.popleft()
    if len(q) >= _LOGIN_LIMIT_PER_MIN:
        raise RateLimitedError("Too many login attempts. Please try again in a minute.")
    q.append(now)


def authenticate_user(db: Session, email: str, password: str, *, client_ip: str = "unknown") -> dict:
    _check_login_rate_limit(client_ip)
    user = get_user_by_email(db, email)
    if user is None or not user.is_active or not verify_password(password, user.password_hash):
        raise UnauthenticatedError("Invalid email or password")

    token = create_access_token(
        {
            "sub": str(user.id),
            "email": user.email,
            "role": user.role,
            "full_name": user.full_name,
        }
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": user,
    }


def get_profile(db: Session, user_id: int):
    user = get_user_by_id(db, user_id)
    if user is None or not user.is_active:
        raise UnauthenticatedError("User account not found or inactive")
    return user
