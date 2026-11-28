"""Purchase order repository."""
from __future__ import annotations

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, joinedload

from app.models.models import PurchaseOrder, PurchaseOrderItem, Vendor


def get_po_by_id(db: Session, po_id: int, *, lock: bool = False) -> PurchaseOrder | None:
    stmt = select(PurchaseOrder).options(
        joinedload(PurchaseOrder.vendor),
        joinedload(PurchaseOrder.items),
    ).where(PurchaseOrder.id == po_id)
    if lock:
        stmt = stmt.with_for_update()
    return db.scalar(stmt)


def get_po_by_number(db: Session, po_number: str) -> PurchaseOrder | None:
    stmt = select(PurchaseOrder).where(PurchaseOrder.po_number == po_number)
    return db.scalar(stmt)


def list_pos(
    db: Session,
    *,
    vendor_id: int | None = None,
    status: str | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[tuple[PurchaseOrder, str]], int]:
    stmt = select(PurchaseOrder, Vendor.name).join(Vendor, Vendor.id == PurchaseOrder.vendor_id)
    count_stmt = select(func.count(PurchaseOrder.id)).join(Vendor, Vendor.id == PurchaseOrder.vendor_id)

    if vendor_id is not None:
        stmt = stmt.where(PurchaseOrder.vendor_id == vendor_id)
        count_stmt = count_stmt.where(PurchaseOrder.vendor_id == vendor_id)
    if status:
        stmt = stmt.where(PurchaseOrder.status == status)
        count_stmt = count_stmt.where(PurchaseOrder.status == status)
    if search:
        pattern = f"%{search.strip()}%"
        cond = PurchaseOrder.po_number.ilike(pattern) | Vendor.name.ilike(pattern)
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    total = db.scalar(count_stmt) or 0
    stmt = (
        stmt.order_by(PurchaseOrder.order_date.desc(), PurchaseOrder.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    rows = [(row[0], row[1]) for row in db.execute(stmt).all()]
    return rows, int(total)


def get_po_item_progress(db: Session, po_id: int) -> dict[int, dict[str, str]]:
    """Return received_qty and invoiced_qty per po_item_id for a PO."""
    sql = text("""
        SELECT
            poi.id AS po_item_id,
            COALESCE((
                SELECT SUM(gri.received_quantity)
                FROM goods_receipt_items gri
                WHERE gri.po_item_id = poi.id
            ), 0) AS received_qty,
            COALESCE((
                SELECT SUM(ii.quantity)
                FROM invoice_items ii
                JOIN invoices i ON i.id = ii.invoice_id
                LEFT JOIN v_invoice_duplicate_flags df ON df.invoice_id = i.id AND df.rule = 'NUMBER'
                WHERE ii.po_item_id = poi.id
                  AND i.status <> 'REJECTED'
                  AND df.invoice_id IS NULL
            ), 0) AS invoiced_qty
        FROM purchase_order_items poi
        WHERE poi.po_id = :po_id
    """)
    rows = db.execute(sql, {"po_id": po_id}).mappings().all()
    return {
        int(r["po_item_id"]): {
            "received_qty": str(r["received_qty"]),
            "invoiced_qty": str(r["invoiced_qty"]),
        }
        for r in rows
    }


def next_po_number(db: Session) -> str:
    seq_val = db.execute(text("SELECT COALESCE(MAX(id), 0) + 1 FROM purchase_orders")).scalar_one()
    return f"PO-{seq_val:05d}"
