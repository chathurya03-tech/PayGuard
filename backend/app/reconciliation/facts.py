"""Fetch canonical reconciliation facts from PostgreSQL."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.repositories.sql_loader import load_sql


@dataclass(frozen=True)
class HeaderFacts:
    invoice_id: int
    invoice_number: str
    invoice_number_normalized: str
    invoice_vendor_id: int
    po_id: int
    po_number: str
    po_vendor_id: int
    po_status: str
    subtotal: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    duplicate_of_invoice_id: Optional[int]
    duplicate_rule: Optional[str]  # 'NUMBER' | 'CONTENT' | None


@dataclass(frozen=True)
class LineFact:
    invoice_item_id: int
    line_no: int
    description: str
    po_item_id: Optional[int]
    item_po_id: Optional[int]
    quantity: Decimal
    unit_price: Decimal
    line_total: Decimal
    ordered_quantity: Optional[Decimal]
    po_unit_price: Optional[Decimal]
    received_qty: Decimal
    prior_invoiced_qty: Decimal


@dataclass(frozen=True)
class ReconciliationSettingsSnapshot:
    price_tolerance_pct: Decimal
    price_tolerance_abs: Decimal
    qty_tolerance_units: Decimal
    amount_tolerance: Decimal
    duplicate_window_days: int


def fetch_reconciliation_facts(db: Session, invoice_id: int) -> tuple[HeaderFacts, list[LineFact]]:
    """Query header and line-level reconciliation facts using parameterized SQL."""
    hdr_sql = text("""
        SELECT
            i.id AS invoice_id,
            i.invoice_number,
            i.invoice_number_normalized,
            i.vendor_id AS invoice_vendor_id,
            i.po_id,
            po.po_number,
            po.vendor_id AS po_vendor_id,
            po.status AS po_status,
            i.subtotal,
            i.tax_amount,
            i.total_amount,
            df.duplicate_of_invoice_id,
            df.rule AS duplicate_rule
        FROM invoices i
        JOIN purchase_orders po ON po.id = i.po_id
        LEFT JOIN v_invoice_duplicate_flags df ON df.invoice_id = i.id
        WHERE i.id = :invoice_id
        LIMIT 1
    """)
    h = db.execute(hdr_sql, {"invoice_id": invoice_id}).mappings().one()
    header = HeaderFacts(
        invoice_id=int(h["invoice_id"]),
        invoice_number=str(h["invoice_number"]),
        invoice_number_normalized=str(h["invoice_number_normalized"] or ""),
        invoice_vendor_id=int(h["invoice_vendor_id"]),
        po_id=int(h["po_id"]),
        po_number=str(h["po_number"]),
        po_vendor_id=int(h["po_vendor_id"]),
        po_status=str(h["po_status"]),
        subtotal=Decimal(str(h["subtotal"])),
        tax_amount=Decimal(str(h["tax_amount"])),
        total_amount=Decimal(str(h["total_amount"])),
        duplicate_of_invoice_id=int(h["duplicate_of_invoice_id"]) if h["duplicate_of_invoice_id"] is not None else None,
        duplicate_rule=str(h["duplicate_rule"]) if h["duplicate_rule"] is not None else None,
    )

    line_rows = db.execute(load_sql("reconciliation_facts.sql"), {"invoice_id": invoice_id}).mappings().all()
    lines = [
        LineFact(
            invoice_item_id=int(r["invoice_item_id"]),
            line_no=int(r["line_no"]),
            description=str(r["description"]),
            po_item_id=int(r["po_item_id"]) if r["po_item_id"] is not None else None,
            item_po_id=int(r["item_po_id"]) if r["item_po_id"] is not None else None,
            quantity=Decimal(str(r["quantity"])),
            unit_price=Decimal(str(r["unit_price"])),
            line_total=Decimal(str(r["line_total"])),
            ordered_quantity=Decimal(str(r["ordered_quantity"])) if r["ordered_quantity"] is not None else None,
            po_unit_price=Decimal(str(r["po_unit_price"])) if r["po_unit_price"] is not None else None,
            received_qty=Decimal(str(r["received_qty"])),
            prior_invoiced_qty=Decimal(str(r["prior_invoiced_qty"])),
        )
        for r in line_rows
    ]
    return header, lines
