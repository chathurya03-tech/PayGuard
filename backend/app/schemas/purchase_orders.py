"""Purchase-order schemas."""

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
# Input – line items
# ---------------------------------------------------------------------------

class POItemCreate(BaseModel):
    """Single line item when creating a purchase order."""

    line_no: int = Field(..., ge=1, description="Sequential line number")
    product_code: str | None = Field(
        default=None,
        description="SKU / product code",
    )
    description: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Item description",
    )
    unit_of_measure: str = Field(
        default="EA",
        description="Unit of measure (default: EA)",
    )
    ordered_quantity: str = Field(
        ...,
        description="Ordered quantity (Decimal string)",
    )
    unit_price: str = Field(
        ...,
        description="Unit price (Decimal string)",
    )

    @field_validator("ordered_quantity", "unit_price")
    @classmethod
    def _money_string(cls, v: str) -> str:
        return _validate_money(v)


# ---------------------------------------------------------------------------
# Input – PO header
# ---------------------------------------------------------------------------

class POCreate(BaseModel):
    """Payload for creating a new purchase order."""

    vendor_id: int = Field(..., description="FK to vendor")
    po_number: str | None = Field(
        default=None,
        description="PO number (auto-generated if omitted)",
    )
    order_date: date = Field(..., description="Date the order was placed")
    expected_delivery_date: date | None = Field(
        default=None,
        description="Expected delivery date",
    )
    notes: str | None = Field(
        default=None,
        max_length=2000,
        description="Free-text notes",
    )
    items: list[POItemCreate] = Field(
        ...,
        min_length=1,
        description="One or more line items",
    )


class POUpdate(BaseModel):
    """Payload for patching an existing PO (header only)."""

    expected_delivery_date: date | None = Field(default=None)
    notes: str | None = Field(default=None, max_length=2000)


# ---------------------------------------------------------------------------
# Output – line items
# ---------------------------------------------------------------------------

class POItemResponse(BaseModel):
    """PO line-item returned from the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="PO item ID")
    line_no: int = Field(..., description="Line number")
    product_code: str | None = Field(default=None, description="SKU / product code")
    description: str = Field(..., description="Item description")
    unit_of_measure: str = Field(..., description="Unit of measure")
    ordered_quantity: str = Field(..., description="Ordered qty (Decimal string)")
    unit_price: str = Field(..., description="Unit price (Decimal string)")
    line_total: str = Field(..., description="ordered_quantity × unit_price (Decimal string)")
    received_qty: str = Field(..., description="Total received so far (Decimal string)")
    invoiced_qty: str = Field(..., description="Total invoiced so far (Decimal string)")
    outstanding_qty: str = Field(..., description="ordered_quantity − invoiced_qty (Decimal string)")

    @field_validator(
        "ordered_quantity",
        "unit_price",
        "line_total",
        "received_qty",
        "invoiced_qty",
        "outstanding_qty",
    )
    @classmethod
    def _money_string(cls, v: str) -> str:
        return _validate_money(v)


# ---------------------------------------------------------------------------
# Output – PO header
# ---------------------------------------------------------------------------

class POResponse(BaseModel):
    """PO header returned by list endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="PO ID")
    po_number: str = Field(..., description="PO number")
    vendor_id: int = Field(..., description="FK to vendor")
    vendor_name: str | None = Field(default=None, description="Denormalised vendor name")
    order_date: date = Field(..., description="Order date")
    expected_delivery_date: date | None = Field(default=None, description="Expected delivery")
    status: str = Field(..., description="PO status (OPEN, PARTIALLY_RECEIVED, CLOSED, CANCELLED)")
    total_amount: str = Field(..., description="Sum of line totals (Decimal string)")
    notes: str | None = Field(default=None, description="Notes")
    created_at: datetime = Field(..., description="Record creation timestamp")

    @field_validator("total_amount")
    @classmethod
    def _money_string(cls, v: str) -> str:
        return _validate_money(v)


class PODetailResponse(POResponse):
    """Full PO detail including line items and vendor info."""

    items: list[POItemResponse] = Field(
        default_factory=list,
        description="PO line items",
    )
    vendor_name: str | None = Field(default=None, description="Vendor display name")
