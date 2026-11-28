"""Exception queue repository."""
from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models.models import Discrepancy
from app.repositories.sql_loader import load_sql


def list_open_exceptions(
    db: Session,
    *,
    date_from: datetime.date | None = None,
    date_to: datetime.date | None = None,
    vendor_id: int | None = None,
    kind: str | None = None,
    severity: str | None = None,
    review_state: str | None = None,
) -> list[dict[str, Any]]:
    sql = load_sql("open_exceptions.sql")
    rows = db.execute(
        sql,
        {
            "date_from": date_from,
            "date_to": date_to,
            "vendor_id": vendor_id,
            "kind": kind,
            "severity": severity,
            "review_state": review_state,
        },
    ).mappings().all()
    return [dict(r) for r in rows]


def get_current_discrepancies_for_invoices(
    db: Session, invoice_ids: list[int]
) -> dict[int, list[Discrepancy]]:
    if not invoice_ids:
        return {}
    sql = text("""
        SELECT d.id
        FROM v_current_discrepancies d
        WHERE d.invoice_id = ANY(:invoice_ids)
        ORDER BY d.severity ASC, d.id ASC
    """)
    ids = [r[0] for r in db.execute(sql, {"invoice_ids": invoice_ids}).all()]
    if not ids:
        return {}
    discs = list(db.scalars(select(Discrepancy).where(Discrepancy.id.in_(ids))).all())
    grouped: dict[int, list[Discrepancy]] = {}
    for d in discs:
        grouped.setdefault(d.invoice_id, []).append(d)
    return grouped


def get_exception_summary(db: Session) -> dict[str, Any]:
    sql = text("""
        SELECT
            COUNT(DISTINCT i.id) AS total_flagged,
            COUNT(*) FILTER (WHERE d.severity = 'CRITICAL' AND d.resolution_status = 'OPEN') AS total_open_critical,
            COUNT(*) FILTER (WHERE d.severity = 'WARNING' AND d.resolution_status = 'OPEN') AS total_open_warning,
            COALESCE(SUM(d.amount_impact) FILTER (WHERE d.resolution_status = 'OPEN'), 0) AS total_impact
        FROM invoices i
        JOIN v_current_discrepancies d ON d.invoice_id = i.id
        WHERE i.status = 'FLAGGED'
    """)
    row = db.execute(sql).mappings().one()
    return {
        "total_flagged": int(row["total_flagged"] or 0),
        "total_open_critical": int(row["total_open_critical"] or 0),
        "total_open_warning": int(row["total_open_warning"] or 0),
        "total_impact": str(row["total_impact"] or "0.00"),
    }


def get_discrepancy_by_id(db: Session, discrepancy_id: int) -> Discrepancy | None:
    return db.get(Discrepancy, discrepancy_id)
