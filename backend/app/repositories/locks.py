"""Global row-level locking helpers to enforce deadlock-free lock ordering.

Lock order (global invariant):
1. purchase_orders row FOR UPDATE
2. invoices rows FOR UPDATE ordered by id
3. everything else
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import NotFoundError
from app.models.models import Invoice, PurchaseOrder


def lock_po(db: Session, po_id: int) -> PurchaseOrder:
    """Acquire FOR UPDATE lock on a PurchaseOrder row."""
    po = db.scalar(select(PurchaseOrder).where(PurchaseOrder.id == po_id).with_for_update())
    if po is None:
        raise NotFoundError(f"Purchase Order {po_id} not found")
    return po


def lock_invoice_context(db: Session, invoice_id: int) -> tuple[PurchaseOrder, Invoice]:
    """Lock the parent PO first, then the target Invoice row (global lock order)."""
    po_id = db.scalar(select(Invoice.po_id).where(Invoice.id == invoice_id))
    if po_id is None:
        raise NotFoundError(f"Invoice {invoice_id} not found")
    po = lock_po(db, int(po_id))
    invoice = db.scalar(select(Invoice).where(Invoice.id == invoice_id).with_for_update())
    if invoice is None:
        raise NotFoundError(f"Invoice {invoice_id} not found")
    return po, invoice


def lock_po_invoices(db: Session, po_id: int) -> list[Invoice]:
    """Lock all non-terminal invoices for a PO in deterministic id order (after PO lock)."""
    stmt = (
        select(Invoice)
        .where(Invoice.po_id == po_id, Invoice.status.notin_(["APPROVED", "REJECTED"]))
        .order_by(Invoice.id.asc())
        .with_for_update()
    )
    return list(db.scalars(stmt).all())
