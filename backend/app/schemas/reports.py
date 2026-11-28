"""Reporting & dashboard schemas."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _validate_money(value: str) -> str:
    try:
        Decimal(value)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"Invalid money value: {value!r}") from exc
    return value


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

class DashboardSummary(BaseModel):
    """High-level KPIs for the main dashboard."""

    total_invoices: int = Field(..., description="Total invoice count")
    pending_count: int = Field(..., description="Invoices in PENDING status")
    matched_count: int = Field(..., description="Invoices in MATCHED status")
    flagged_count: int = Field(..., description="Invoices in FLAGGED status")
    approved_count: int = Field(..., description="Invoices in APPROVED status")
    rejected_count: int = Field(..., description="Invoices in REJECTED status")
    total_invoice_value: str = Field(
        ...,
        description="Sum of all invoice totals (Decimal string)",
    )
    open_discrepancy_value: str = Field(
        ...,
        description="Sum of unresolved discrepancy impacts (Decimal string)",
    )
    outstanding_approvals: int = Field(
        ...,
        description="Invoices awaiting approval decision",
    )

    @field_validator("total_invoice_value", "open_discrepancy_value")
    @classmethod
    def _money_string(cls, v: str) -> str:
        return _validate_money(v)


# ---------------------------------------------------------------------------
# Vendor spend
# ---------------------------------------------------------------------------

class VendorSpend(BaseModel):
    """Vendor spending breakdown."""

    vendor_id: int = Field(..., description="Vendor ID")
    vendor_name: str = Field(..., description="Vendor name")
    spend: str = Field(..., description="Total spend (Decimal string)")
    invoice_count: int = Field(..., description="Number of invoices")
    share_pct: float = Field(
        ...,
        description="Percentage share of total spend",
    )
    rank: int = Field(..., description="Rank by spend (1 = highest)")

    @field_validator("spend")
    @classmethod
    def _money_string(cls, v: str) -> str:
        return _validate_money(v)


# ---------------------------------------------------------------------------
# Monthly trend
# ---------------------------------------------------------------------------

class MonthlyTrend(BaseModel):
    """Month-over-month invoice & discrepancy trend."""

    month: str = Field(
        ...,
        description="Month label (e.g. '2026-01')",
    )
    invoice_count: int = Field(..., description="Invoices created this month")
    invoice_value: str = Field(
        ...,
        description="Total invoice value this month (Decimal string)",
    )
    flagged_count: int = Field(..., description="Flagged invoices this month")
    mom_change_pct: float | None = Field(
        default=None,
        description="Month-over-month % change in invoice value",
    )

    @field_validator("invoice_value")
    @classmethod
    def _money_string(cls, v: str) -> str:
        return _validate_money(v)


# ---------------------------------------------------------------------------
# Discrepancy distribution
# ---------------------------------------------------------------------------

class DiscrepancyDistribution(BaseModel):
    """Distribution of discrepancies by kind × severity."""

    kind: str = Field(..., description="Discrepancy kind")
    severity: str = Field(..., description="CRITICAL | WARNING")
    count: int = Field(..., description="Number of discrepancies")
    amount: str = Field(..., description="Total monetary impact (Decimal string)")

    @field_validator("amount")
    @classmethod
    def _money_string(cls, v: str) -> str:
        return _validate_money(v)


# ---------------------------------------------------------------------------
# Recent activity
# ---------------------------------------------------------------------------

class RecentActivity(BaseModel):
    """An audit-log-style activity entry for the dashboard feed."""

    id: int = Field(..., description="Activity / audit-log ID")
    entity_type: str = Field(..., description="Entity type (invoice, vendor, …)")
    entity_id: int = Field(..., description="Entity ID")
    action: str = Field(..., description="Action performed")
    actor_name: str | None = Field(default=None, description="Actor display name")
    created_at: datetime = Field(..., description="Event timestamp")


# ---------------------------------------------------------------------------
# Vendor discrepancy rate
# ---------------------------------------------------------------------------

class VendorDiscrepancyRate(BaseModel):
    """Vendor-level discrepancy-rate ranking."""

    vendor_id: int = Field(..., description="Vendor ID")
    vendor_name: str = Field(..., description="Vendor name")
    invoice_count: int = Field(..., description="Total invoices from vendor")
    flagged_count: int = Field(..., description="Flagged invoices from vendor")
    flagged_rate: float = Field(
        ...,
        description="Fraction of invoices flagged (0.0 – 1.0)",
    )
    percent_rank: float = Field(
        ...,
        description="Percentile rank (0.0 = best, 1.0 = worst)",
    )


# ---------------------------------------------------------------------------
# Pending-approval aging
# ---------------------------------------------------------------------------

class PendingApprovalAging(BaseModel):
    """Aging buckets for invoices awaiting approval."""

    vendor_name: str | None = Field(
        default=None,
        description="Vendor name (None = aggregate row)",
    )
    bucket_0_7: int = Field(..., description="Invoices pending 0–7 days")
    bucket_8_30: int = Field(..., description="Invoices pending 8–30 days")
    bucket_31_plus: int = Field(..., description="Invoices pending 31+ days")
    total: int = Field(..., description="Total pending invoices in row")


# ---------------------------------------------------------------------------
# Duplicate report
# ---------------------------------------------------------------------------

class DuplicateReport(BaseModel):
    """Suspected duplicate invoice pair."""

    invoice_id: int = Field(..., description="ID of the duplicate invoice")
    invoice_number: str = Field(..., description="Invoice number of the duplicate")
    duplicate_of_id: int = Field(..., description="ID of the original invoice")
    duplicate_of_number: str = Field(
        ...,
        description="Invoice number of the original",
    )
    vendor_name: str = Field(..., description="Vendor name")
    rule: str = Field(..., description="Matching rule that flagged the pair")
    invoice_date: date = Field(..., description="Date of the duplicate invoice")
    total_amount: str = Field(..., description="Total amount (Decimal string)")

    @field_validator("total_amount")
    @classmethod
    def _money_string(cls, v: str) -> str:
        return _validate_money(v)


# ---------------------------------------------------------------------------
# Reconciliation settings
# ---------------------------------------------------------------------------

class ReconciliationSettingsResponse(BaseModel):
    """Current reconciliation tolerance / settings."""

    model_config = ConfigDict(from_attributes=True)

    price_tolerance_pct: str = Field(
        ...,
        description="Price tolerance percentage (Decimal string, e.g. '0.05')",
    )
    price_tolerance_abs: str = Field(
        ...,
        description="Absolute price tolerance (Decimal string)",
    )
    qty_tolerance_units: str = Field(
        ...,
        description="Quantity tolerance in units (Decimal string)",
    )
    amount_tolerance: str = Field(
        ...,
        description="Total-amount tolerance (Decimal string)",
    )
    duplicate_window_days: int = Field(
        ...,
        description="Days within which to check for duplicates",
    )
    updated_by: int | None = Field(
        default=None,
        description="User who last updated settings",
    )
    updated_at: datetime | None = Field(
        default=None,
        description="When settings were last updated",
    )

    @field_validator(
        "price_tolerance_pct",
        "price_tolerance_abs",
        "qty_tolerance_units",
        "amount_tolerance",
    )
    @classmethod
    def _money_string(cls, v: str) -> str:
        return _validate_money(v)


class ReconciliationSettingsUpdate(BaseModel):
    """Payload for updating reconciliation settings (all optional)."""

    price_tolerance_pct: str | None = Field(default=None)
    price_tolerance_abs: str | None = Field(default=None)
    qty_tolerance_units: str | None = Field(default=None)
    amount_tolerance: str | None = Field(default=None)
    duplicate_window_days: int | None = Field(default=None)

    @field_validator(
        "price_tolerance_pct",
        "price_tolerance_abs",
        "qty_tolerance_units",
        "amount_tolerance",
        mode="before",
    )
    @classmethod
    def _money_string(cls, v: str | None) -> str | None:
        if v is not None:
            return _validate_money(v)
        return v
