"""Goods-receipt (GRN) schemas."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _validate_money(value: str) -> str:
    try:
        Decimal(value)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"Invalid money value: {value!r}") from exc
    return value


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------

class GRNItemCreate(BaseModel):
    """Single line item in a goods receipt."""

    po_item_id: int = Field(..., description="FK to the PO line item")
    received_quantity: str = Field(
        ...,
        description="Quantity received (Decimal string)",
    )

    @field_validator("received_quantity")
    @classmethod
    def _money_string(cls, v: str) -> str:
        return _validate_money(v)


class GRNCreate(BaseModel):
    """Payload for creating a new goods-receipt note."""

    po_id: int = Field(..., description="FK to purchase order")
    grn_number: str | None = Field(
        default=None,
        description="GRN number (auto-generated if omitted)",
    )
    receipt_date: date = Field(..., description="Date goods were received")
    notes: str | None = Field(
        default=None,
        max_length=2000,
        description="Free-text notes",
    )
    items: list[GRNItemCreate] = Field(
        ...,
        min_length=1,
        description="One or more received items",
    )


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

class GRNResponse(BaseModel):
    """GRN header returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="GRN ID")
    grn_number: str = Field(..., description="GRN reference number")
    po_id: int = Field(..., description="FK to purchase order")
    receipt_date: date = Field(..., description="Receipt date")
    received_by_user_id: int | None = Field(
        default=None,
        description="User who recorded the receipt",
    )
    notes: str | None = Field(default=None, description="Notes")
    created_at: datetime = Field(..., description="Record creation timestamp")


class GRNItemResponse(BaseModel):
    """GRN line-item returned from the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="GRN item ID")
    grn_id: int = Field(..., description="FK to GRN header")
    po_item_id: int = Field(..., description="FK to PO line item")
    po_id: int = Field(..., description="FK to purchase order")
    received_quantity: str = Field(
        ...,
        description="Quantity received (Decimal string)",
    )
    product_description: str | None = Field(
        default=None,
        description="Description copied from PO item",
    )

    @field_validator("received_quantity")
    @classmethod
    def _money_string(cls, v: str) -> str:
        return _validate_money(v)


class GRNDetailResponse(GRNResponse):
    """Full GRN detail including line items."""

    items: list[GRNItemResponse] = Field(
        default_factory=list,
        description="Received line items",
    )
