"""Invoice repository."""
from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, joinedload

from app.models.models import (
    Approval,
    Discrepancy,
    InvestigationNote,
    Invoice,
    InvoiceItem,
    PurchaseOrder,
    ReconciliationLineResult,
    ReconciliationRun,
    Vendor,
)


def get_invoice_by_id(db: Session, invoice_id: int, *, lock: bool = False) -> Invoice | None:
    stmt = (
        select(Invoice)
        .options(
            joinedload(Invoice.vendor),
            joinedload(Invoice.purchase_order),
            joinedload(Invoice.items),
            joinedload(Invoice.approval),
        )
        .where(Invoice.id == invoice_id)
    )
    if lock:
        stmt = stmt.with_for_update()
    return db.scalar(stmt)


def get_invoice_by_number_and_vendor(db: Session, vendor_id: int, invoice_number: str) -> Invoice | None:
    stmt = select(Invoice).where(
        Invoice.vendor_id == vendor_id,
        Invoice.invoice_number == invoice_number,
    )
    return db.scalar(stmt)


def list_invoices(
    db: Session,
    *,
    status: str | None = None,
    vendor_id: int | None = None,
    po_id: int | None = None,
    date_from: datetime.date | None = None,
    date_to: datetime.date | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    """List invoices with vendor/PO names and open discrepancy counts."""
    where_clauses = ["1=1"]
    params: dict[str, Any] = {
        "limit": page_size,
        "offset": (page - 1) * page_size,
    }
    if status:
        where_clauses.append("i.status = :status")
        params["status"] = status
    if vendor_id is not None:
        where_clauses.append("i.vendor_id = :vendor_id")
        params["vendor_id"] = vendor_id
    if po_id is not None:
        where_clauses.append("i.po_id = :po_id")
        params["po_id"] = po_id
    if date_from is not None:
        where_clauses.append("i.invoice_date >= :date_from")
        params["date_from"] = date_from
    if date_to is not None:
        where_clauses.append("i.invoice_date <= :date_to")
        params["date_to"] = date_to
    if search:
        where_clauses.append("(i.invoice_number ILIKE :search OR v.name ILIKE :search OR po.po_number ILIKE :search)")
        params["search"] = f"%{search.strip()}%"

    where_sql = " AND ".join(where_clauses)

    count_sql = text(f"""
        SELECT COUNT(*)
        FROM invoices i
        JOIN vendors v ON v.id = i.vendor_id
        JOIN purchase_orders po ON po.id = i.po_id
        WHERE {where_sql}
    """)
    total = int(db.execute(count_sql, params).scalar_one() or 0)

    list_sql = text(f"""
        SELECT
            i.id, i.invoice_number, i.vendor_id, v.name AS vendor_name,
            i.po_id, po.po_number, i.invoice_date, i.due_date,
            i.subtotal, i.tax_amount, i.total_amount, i.status, i.notes, i.created_at,
            COALESCE((
                SELECT COUNT(*) FROM v_current_discrepancies d
                WHERE d.invoice_id = i.id AND d.resolution_status = 'OPEN' AND d.severity = 'CRITICAL'
            ), 0) AS open_critical_count,
            COALESCE((
                SELECT COUNT(*) FROM v_current_discrepancies d
                WHERE d.invoice_id = i.id AND d.resolution_status = 'OPEN' AND d.severity = 'WARNING'
            ), 0) AS open_warning_count
        FROM invoices i
        JOIN vendors v ON v.id = i.vendor_id
        JOIN purchase_orders po ON po.id = i.po_id
        WHERE {where_sql}
        ORDER BY i.invoice_date DESC, i.id DESC
        LIMIT :limit OFFSET :offset
    """)
    rows = [dict(r) for r in db.execute(list_sql, params).mappings().all()]
    return rows, total


def get_latest_run(db: Session, invoice_id: int) -> ReconciliationRun | None:
    stmt = (
        select(ReconciliationRun)
        .options(
            joinedload(ReconciliationRun.line_results),
            joinedload(ReconciliationRun.discrepancies),
        )
        .where(ReconciliationRun.invoice_id == invoice_id)
        .order_by(ReconciliationRun.run_number.desc())
        .limit(1)
    )
    return db.scalar(stmt)


def list_runs(db: Session, invoice_id: int) -> list[ReconciliationRun]:
    stmt = (
        select(ReconciliationRun)
        .where(ReconciliationRun.invoice_id == invoice_id)
        .order_by(ReconciliationRun.run_number.desc())
    )
    return list(db.scalars(stmt).all())


def list_notes(db: Session, invoice_id: int) -> list[dict[str, Any]]:
    sql = text("""
        SELECT n.id, n.invoice_id, n.discrepancy_id, n.author_id, u.full_name AS author_name, n.body, n.created_at
        FROM investigation_notes n
        JOIN users u ON u.id = n.author_id
        WHERE n.invoice_id = :invoice_id
        ORDER BY n.created_at ASC, n.id ASC
    """)
    return [dict(r) for r in db.execute(sql, {"invoice_id": invoice_id}).mappings().all()]


def list_sibling_invoice_ids(db: Session, po_id: int, exclude_invoice_id: int) -> list[int]:
    stmt = select(Invoice.id).where(
        Invoice.po_id == po_id,
        Invoice.id != exclude_invoice_id,
        Invoice.status.notin_(["APPROVED", "REJECTED"]),
    )
    return [int(r) for r in db.scalars(stmt).all()]
