"""Exception-queue schemas (flagged invoices awaiting review)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel, Field, field_validator

from .invoices import DiscrepancyResponse


def _validate_money(value: str) -> str:
    try:
        Decimal(value)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"Invalid money value: {value!r}") from exc
    return value


class ExceptionListItem(BaseModel):
    """Single row in the exception-queue list."""

    invoice_id: int = Field(..., description="FK to invoice")
    invoice_number: str = Field(..., description="Supplier invoice number")
    vendor_name: str = Field(..., description="Vendor display name")
    po_number: str = Field(..., description="PO reference number")
    invoice_date: date = Field(..., description="Invoice date")
    total_amount: str = Field(..., description="Invoice total (Decimal string)")
    status: str = Field(..., description="Current invoice status")
    discrepancies: list[DiscrepancyResponse] = Field(
        default_factory=list,
        description="Open discrepancies for this invoice",
    )

    @field_validator("total_amount")
    @classmethod
    def _money_string(cls, v: str) -> str:
        return _validate_money(v)


class ExceptionSummary(BaseModel):
    """Aggregate counts for the exception queue."""

    total_flagged: int = Field(..., description="Total flagged invoices")
    total_open_critical: int = Field(
        ...,
        description="Total unresolved CRITICAL discrepancies",
    )
    total_open_warning: int = Field(
        ...,
        description="Total unresolved WARNING discrepancies",
    )
    total_impact: str = Field(
        ...,
        description="Aggregate monetary impact (Decimal string)",
    )

    @field_validator("total_impact")
    @classmethod
    def _money_string(cls, v: str) -> str:
        return _validate_money(v)


class ReviewRequest(BaseModel):
    """Payload for reviewing (accepting / waiving) a discrepancy."""

    note: str | None = Field(
        default=None,
        max_length=4000,
        description="Optional reviewer note",
    )
