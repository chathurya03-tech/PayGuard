"""Invoice, reconciliation, discrepancy, notes and audit-log schemas."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .vendors import VendorResponse


def _validate_money(value: str) -> str:
    try:
        Decimal(value)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"Invalid money value: {value!r}") from exc
    return value


# ---------------------------------------------------------------------------
# Input – line items
# ---------------------------------------------------------------------------

class InvoiceItemCreate(BaseModel):
    """Single line item when creating an invoice."""

    line_no: int = Field(..., ge=1, description="Sequential line number")
    po_item_id: int | None = Field(
        default=None,
        description="FK to PO line item (if matched)",
    )
    description: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Item / service description",
    )
    quantity: str = Field(..., description="Invoiced quantity (Decimal string)")
    unit_price: str = Field(..., description="Unit price (Decimal string)")
    line_total: str = Field(..., description="Line total (Decimal string)")

    @field_validator("quantity", "unit_price", "line_total")
    @classmethod
    def _money_string(cls, v: str) -> str:
        return _validate_money(v)


# ---------------------------------------------------------------------------
# Input – invoice header
# ---------------------------------------------------------------------------

class InvoiceCreate(BaseModel):
    """Payload for creating a new invoice."""

    invoice_number: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Supplier invoice number",
    )
    vendor_id: int = Field(..., description="FK to vendor")
    po_id: int = Field(..., description="FK to purchase order")
    invoice_date: date = Field(..., description="Date on the invoice")
    due_date: date | None = Field(
        default=None,
        description="Payment due date",
    )
    subtotal: str = Field(..., description="Subtotal before tax (Decimal string)")
    tax_amount: str = Field(..., description="Tax amount (Decimal string)")
    total_amount: str = Field(..., description="Grand total (Decimal string)")
    notes: str | None = Field(
        default=None,
        max_length=2000,
        description="Free-text notes",
    )
    items: list[InvoiceItemCreate] = Field(
        ...,
        min_length=1,
        description="One or more invoice line items",
    )

    @field_validator("subtotal", "tax_amount", "total_amount")
    @classmethod
    def _money_string(cls, v: str) -> str:
        return _validate_money(v)


# ---------------------------------------------------------------------------
# Output – invoice header
# ---------------------------------------------------------------------------

class InvoiceResponse(BaseModel):
    """Invoice header returned by list / detail endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Invoice ID")
    invoice_number: str = Field(..., description="Supplier invoice number")
    vendor_id: int = Field(..., description="FK to vendor")
    vendor_name: str | None = Field(default=None, description="Denormalised vendor name")
    po_id: int = Field(..., description="FK to purchase order")
    po_number: str | None = Field(default=None, description="Denormalised PO number")
    invoice_date: date = Field(..., description="Invoice date")
    due_date: date | None = Field(default=None, description="Payment due date")
    subtotal: str = Field(..., description="Subtotal (Decimal string)")
    tax_amount: str = Field(..., description="Tax (Decimal string)")
    total_amount: str = Field(..., description="Grand total (Decimal string)")
    status: str = Field(
        ...,
        description="PENDING | MATCHED | FLAGGED | APPROVED | REJECTED",
    )
    notes: str | None = Field(default=None, description="Notes")
    created_at: datetime = Field(..., description="Record creation timestamp")
    open_critical_count: int = Field(
        default=0,
        description="Unresolved CRITICAL discrepancies",
    )
    open_warning_count: int = Field(
        default=0,
        description="Unresolved WARNING discrepancies",
    )

    @field_validator("subtotal", "tax_amount", "total_amount")
    @classmethod
    def _money_string(cls, v: str) -> str:
        return _validate_money(v)


# ---------------------------------------------------------------------------
# Approval / rejection
# ---------------------------------------------------------------------------

class ApproveRequest(BaseModel):
    """Payload submitted when approving an invoice."""

    override: bool = Field(
        default=False,
        description="Force-approve despite open discrepancies",
    )
    override_reason: str | None = Field(
        default=None,
        description="Justification when override=True",
    )
    comment: str | None = Field(
        default=None,
        description="Optional approval comment",
    )


class RejectRequest(BaseModel):
    """Payload submitted when rejecting an invoice."""

    reason: str = Field(
        ...,
        min_length=10,
        max_length=2000,
        description="Mandatory rejection reason",
    )


# ---------------------------------------------------------------------------
# Reconciliation
# ---------------------------------------------------------------------------

class ReconciliationRunResponse(BaseModel):
    """Summary of a single reconciliation run."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Run ID")
    invoice_id: int = Field(..., description="FK to invoice")
    run_number: int = Field(..., description="Sequential run counter for this invoice")
    trigger_reason: str = Field(..., description="Why the run was triggered")
    result_status: str = Field(
        ...,
        description="MATCHED | FLAGGED",
    )
    critical_count: int = Field(..., description="CRITICAL discrepancies found")
    warning_count: int = Field(..., description="WARNING discrepancies found")
    total_discrepancy_amount: str = Field(
        ...,
        description="Sum of discrepancy impacts (Decimal string)",
    )
    created_at: datetime = Field(..., description="Run timestamp")

    @field_validator("total_discrepancy_amount")
    @classmethod
    def _money_string(cls, v: str) -> str:
        return _validate_money(v)


class LineResultResponse(BaseModel):
    """Per-line reconciliation comparison result."""

    model_config = ConfigDict(from_attributes=True)

    invoice_item_id: int = Field(..., description="FK to invoice line item")
    po_item_id: int | None = Field(default=None, description="FK to PO line item")
    ordered_qty: str = Field(..., description="PO ordered qty (Decimal string)")
    received_qty_to_date: str = Field(
        ...,
        description="Total received qty to date (Decimal string)",
    )
    prior_invoiced_qty: str = Field(
        ...,
        description="Qty invoiced on earlier invoices (Decimal string)",
    )
    invoiced_qty: str = Field(..., description="Qty on this invoice (Decimal string)")
    allowed_qty: str = Field(
        ...,
        description="Max billable qty remaining (Decimal string)",
    )
    po_unit_price: str = Field(..., description="PO unit price (Decimal string)")
    invoice_unit_price: str = Field(
        ...,
        description="Invoice unit price (Decimal string)",
    )
    expected_line_total: str = Field(
        ...,
        description="Expected line total (Decimal string)",
    )
    invoice_line_total: str = Field(
        ...,
        description="Actual invoice line total (Decimal string)",
    )
    variance_amount: str = Field(
        ...,
        description="Difference: invoice − expected (Decimal string)",
    )
    line_status: str = Field(
        ...,
        description="MATCHED | CRITICAL | WARNING",
    )
    description: str | None = Field(
        default=None,
        description="Human-readable variance description",
    )

    @field_validator(
        "ordered_qty",
        "received_qty_to_date",
        "prior_invoiced_qty",
        "invoiced_qty",
        "allowed_qty",
        "po_unit_price",
        "invoice_unit_price",
        "expected_line_total",
        "invoice_line_total",
        "variance_amount",
    )
    @classmethod
    def _money_string(cls, v: str) -> str:
        return _validate_money(v)


class DiscrepancyResponse(BaseModel):
    """Individual discrepancy raised by the reconciliation engine."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Discrepancy ID")
    run_id: int = Field(..., description="FK to reconciliation run")
    invoice_id: int = Field(..., description="FK to invoice")
    invoice_item_id: int | None = Field(
        default=None,
        description="FK to invoice line item (if line-level)",
    )
    po_item_id: int | None = Field(
        default=None,
        description="FK to PO line item",
    )
    kind: str = Field(
        ...,
        description="Discrepancy type (e.g. PRICE_MISMATCH, QTY_EXCEEDS_RECEIVED)",
    )
    severity: str = Field(..., description="CRITICAL | WARNING")
    expected_value: str = Field(
        ...,
        description="What the system expected (Decimal string)",
    )
    actual_value: str = Field(
        ...,
        description="What the invoice contained (Decimal string)",
    )
    amount_impact: str = Field(
        ...,
        description="Monetary impact of the discrepancy (Decimal string)",
    )
    message: str = Field(..., description="Human-readable explanation")
    related_invoice_id: int | None = Field(
        default=None,
        description="FK to a related invoice (e.g. suspected duplicate)",
    )
    fingerprint: str = Field(
        ...,
        description="De-duplication fingerprint for this discrepancy",
    )
    resolution_status: str = Field(
        ...,
        description="OPEN | ACCEPTED | WAIVED | CORRECTED",
    )
    reviewed_by: int | None = Field(
        default=None,
        description="User who reviewed this discrepancy",
    )
    reviewed_at: datetime | None = Field(
        default=None,
        description="When the discrepancy was reviewed",
    )

    @field_validator("expected_value", "actual_value", "amount_impact")
    @classmethod
    def _money_string(cls, v: str) -> str:
        return _validate_money(v)


# ---------------------------------------------------------------------------
# Invoice detail (composite)
# ---------------------------------------------------------------------------

class InvoiceDetailResponse(BaseModel):
    """Full invoice detail aggregating related entities."""

    invoice: InvoiceResponse = Field(..., description="Invoice header")
    vendor: VendorResponse = Field(..., description="Vendor details")
    po_summary: dict[str, Any] = Field(
        default_factory=dict,
        description="PO header summary (id, po_number, status, total_amount)",
    )
    grns: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Related GRN summaries",
    )
    line_comparison: list[LineResultResponse] = Field(
        default_factory=list,
        description="Per-line reconciliation results",
    )
    discrepancies: list[DiscrepancyResponse] = Field(
        default_factory=list,
        description="All discrepancies for the latest run",
    )
    approval: dict[str, Any] | None = Field(
        default=None,
        description="Approval / rejection record if any",
    )
    available_actions: list[str] = Field(
        default_factory=list,
        description="Actions the current user may perform",
    )
    notes: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Discussion notes",
    )


# ---------------------------------------------------------------------------
# Notes
# ---------------------------------------------------------------------------

class NoteCreate(BaseModel):
    """Payload for adding a note to an invoice or discrepancy."""

    body: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        description="Note body text",
    )


class NoteResponse(BaseModel):
    """Note returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Note ID")
    invoice_id: int | None = Field(default=None, description="FK to invoice")
    discrepancy_id: int | None = Field(default=None, description="FK to discrepancy")
    author_id: int = Field(..., description="FK to authoring user")
    author_name: str = Field(..., description="Display name of the author")
    body: str = Field(..., description="Note body")
    created_at: datetime = Field(..., description="Creation timestamp")


# ---------------------------------------------------------------------------
# Audit log
# ---------------------------------------------------------------------------

class AuditLogResponse(BaseModel):
    """Audit log entry returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Audit log ID")
    entity_type: str = Field(..., description="Type of entity (invoice, vendor, …)")
    entity_id: int = Field(..., description="ID of the affected entity")
    action: str = Field(..., description="Action performed (created, updated, approved, …)")
    actor_user_id: int | None = Field(default=None, description="User who performed the action")
    actor_type: str = Field(..., description="USER | SYSTEM")
    before: dict[str, Any] | None = Field(
        default=None,
        description="Snapshot before the change",
    )
    after: dict[str, Any] | None = Field(
        default=None,
        description="Snapshot after the change",
    )
    metadata: dict[str, Any] | None = Field(
        default=None,
        description="Additional context",
    )
    created_at: datetime = Field(..., description="Event timestamp")
