"""Vendor repository."""
from __future__ import annotations

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models.models import Vendor


def get_vendor_by_id(db: Session, vendor_id: int) -> Vendor | None:
    return db.get(Vendor, vendor_id)


def list_vendors(
    db: Session,
    *,
    search: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[Vendor], int]:
    stmt = select(Vendor)
    count_stmt = select(func.count(Vendor.id))

    if search:
        pattern = f"%{search.strip()}%"
        cond = Vendor.name.ilike(pattern) | Vendor.email.ilike(pattern) | Vendor.tax_id.ilike(pattern)
        stmt = stmt.where(cond)
        count_stmt = count_stmt.where(cond)

    if status:
        stmt = stmt.where(Vendor.status == status)
        count_stmt = count_stmt.where(Vendor.status == status)

    total = db.scalar(count_stmt) or 0
    stmt = stmt.order_by(Vendor.name.asc(), Vendor.id.asc()).offset((page - 1) * page_size).limit(page_size)
    return list(db.scalars(stmt).all()), int(total)


def get_vendor_stats(db: Session, vendor_id: int) -> dict:
    """Compute vendor spending and discrepancy stats via SQL."""
    sql = text("""
        SELECT
            COUNT(i.id) AS invoice_count,
            COALESCE(SUM(i.total_amount) FILTER (WHERE i.status <> 'REJECTED'), 0) AS total_billed,
            COUNT(i.id) FILTER (WHERE i.status = 'FLAGGED') AS flagged_count,
            COALESCE((
                SELECT SUM(d.amount_impact)
                FROM v_current_discrepancies d
                JOIN invoices fi ON fi.id = d.invoice_id
                WHERE fi.vendor_id = :vendor_id
                  AND fi.status = 'FLAGGED'
                  AND d.resolution_status = 'OPEN'
            ), 0) AS open_discrepancy_value,
            MAX(i.invoice_date) AS last_invoice_date
        FROM invoices i
        WHERE i.vendor_id = :vendor_id
    """)
    row = db.execute(sql, {"vendor_id": vendor_id}).mappings().one()
    inv_count = int(row["invoice_count"])
    flagged_count = int(row["flagged_count"])
    flagged_rate = round(flagged_count / inv_count, 4) if inv_count > 0 else 0.0
    return {
        "invoice_count": inv_count,
        "total_billed": str(row["total_billed"]),
        "flagged_count": flagged_count,
        "flagged_rate": flagged_rate,
        "open_discrepancy_value": str(row["open_discrepancy_value"]),
        "last_invoice_date": row["last_invoice_date"],
    }
