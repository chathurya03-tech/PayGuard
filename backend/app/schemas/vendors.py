"""Vendor-related schemas."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def _validate_money(value: str) -> str:
    """Ensure *value* is a valid Decimal string."""
    try:
        Decimal(value)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"Invalid money value: {value!r}") from exc
    return value


# ---------------------------------------------------------------------------
# Input schemas
# ---------------------------------------------------------------------------

class VendorCreate(BaseModel):
    """Payload for creating a new vendor."""

    name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Legal / display name of the vendor",
    )
    email: EmailStr | None = Field(
        default=None,
        description="Primary contact email",
    )
    phone: str | None = Field(
        default=None,
        max_length=50,
        description="Primary contact phone",
    )
    address: str | None = Field(
        default=None,
        max_length=1000,
        description="Mailing / billing address",
    )
    tax_id: str | None = Field(
        default=None,
        pattern=r"^\d{2}[A-Z]{5}\d{4}[A-Z]{1}[A-Z\d]{1}[Z]{1}[A-Z\d]{1}$",
        description="GSTIN (15-character Indian tax ID)",
    )


class VendorUpdate(BaseModel):
    """Payload for patching an existing vendor (all fields optional)."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    email: EmailStr | None = Field(default=None)
    phone: str | None = Field(default=None, max_length=50)
    address: str | None = Field(default=None, max_length=1000)
    tax_id: str | None = Field(
        default=None,
        pattern=r"^\d{2}[A-Z]{5}\d{4}[A-Z]{1}[A-Z\d]{1}[Z]{1}[A-Z\d]{1}$",
    )
    status: Literal["ACTIVE", "INACTIVE"] | None = Field(
        default=None,
        description="Vendor lifecycle status",
    )


# ---------------------------------------------------------------------------
# Output schemas
# ---------------------------------------------------------------------------

class VendorResponse(BaseModel):
    """Full vendor record returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Vendor ID")
    name: str = Field(..., description="Vendor name")
    email: str | None = Field(default=None, description="Contact email")
    phone: str | None = Field(default=None, description="Contact phone")
    address: str | None = Field(default=None, description="Address")
    tax_id: str | None = Field(default=None, description="GSTIN")
    status: str = Field(..., description="ACTIVE or INACTIVE")
    created_at: datetime = Field(..., description="Record creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")


class VendorStats(BaseModel):
    """Aggregated statistics for a single vendor."""

    invoice_count: int = Field(..., description="Total invoices from this vendor")
    total_billed: str = Field(..., description="Cumulative billed amount (Decimal string)")
    flagged_count: int = Field(..., description="Number of flagged invoices")
    flagged_rate: float = Field(
        ...,
        description="Fraction of invoices flagged (0.0 – 1.0)",
    )
    open_discrepancy_value: str = Field(
        ...,
        description="Sum of unresolved discrepancy impacts (Decimal string)",
    )
    last_invoice_date: date | None = Field(
        default=None,
        description="Date of the most recent invoice",
    )

    @field_validator("total_billed", "open_discrepancy_value")
    @classmethod
    def _money_string(cls, v: str) -> str:
        return _validate_money(v)
