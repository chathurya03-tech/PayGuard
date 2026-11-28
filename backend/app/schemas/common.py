"""Common / shared schemas used across the LedgerPilot API."""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


# ---------------------------------------------------------------------------
# Pagination helpers
# ---------------------------------------------------------------------------

class PaginationMeta(BaseModel):
    """Metadata returned with every paginated list."""

    page: int = Field(..., description="Current page number (1-based)")
    page_size: int = Field(..., description="Items per page")
    total: int = Field(..., description="Total items matching the query")


class PaginationParams(BaseModel):
    """Query-string parameters accepted by list endpoints."""

    page: int = Field(default=1, ge=1, description="Page number (1-based)")
    page_size: int = Field(
        default=25,
        ge=1,
        le=100,
        description="Items per page (max 100)",
    )
    sort: str | None = Field(
        default=None,
        description="Sort expression, e.g. '-created_at' for descending",
    )


# ---------------------------------------------------------------------------
# Envelope wrappers
# ---------------------------------------------------------------------------

class SuccessResponse(BaseModel, Generic[T]):
    """Single-item success envelope."""

    data: T


class ListMeta(BaseModel):
    """Pagination metadata included in list responses."""

    page: int
    page_size: int
    total: int


class ListResponse(BaseModel, Generic[T]):
    """Paginated list envelope."""

    data: list[T]
    meta: ListMeta


# ---------------------------------------------------------------------------
# Error envelope
# ---------------------------------------------------------------------------

class ErrorBody(BaseModel):
    """Structured error body."""

    code: str = Field(..., description="Machine-readable error code")
    message: str = Field(..., description="Human-readable error message")
    details: Any = Field(default={}, description="Additional error context")
    request_id: str = Field(
        default="",
        description="Correlation ID for tracing",
    )


class ErrorResponse(BaseModel):
    """Standard error envelope returned on 4xx / 5xx responses."""

    error: ErrorBody
