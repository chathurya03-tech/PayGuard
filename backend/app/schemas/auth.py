"""Authentication & user schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    """Credentials submitted to obtain a JWT."""

    email: EmailStr = Field(
        ...,
        max_length=255,
        description="User email address",
    )
    password: str = Field(
        ...,
        min_length=1,
        max_length=128,
        description="User password",
    )


class UserResponse(BaseModel):
    """Public user profile included in auth responses and elsewhere."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="User ID")
    email: str = Field(..., description="User email")
    full_name: str = Field(..., description="Display name")
    role: str = Field(..., description="User role (e.g. admin, auditor, viewer)")


class LoginResponse(BaseModel):
    """Payload returned after successful authentication."""

    access_token: str = Field(..., description="JWT access token")
    token_type: str = Field(default="bearer", description="Token type")
    user: UserResponse = Field(..., description="Authenticated user profile")
