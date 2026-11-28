"""Reporting, dashboard analytics, and reconciliation settings service."""
from __future__ import annotations

import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import Invoice, ReconciliationSettings
from app.reconciliation.engine import reconcile_po_invoices
from app.repositories.audit import append_audit_log
from app.repositories.locks import lock_po
from app.repositories.reports import (
    fetch_dashboard_summary,
    fetch_discrepancy_distribution,
    fetch_duplicate_report,
    fetch_monthly_trends,
    fetch_pending_approvals_aging,
    fetch_recent_activity,
    fetch_vendor_discrepancy_rates,
    fetch_vendor_spend,
)
from app.schemas.reports import ReconciliationSettingsUpdate


def get_dashboard_summary_service(
    db: Session,
    *,
    date_from: datetime.date | None = None,
    date_to: datetime.date | None = None,
    vendor_id: int | None = None,
    status: str | None = None,
) -> dict:
    row = fetch_dashboard_summary(db, date_from=date_from, date_to=date_to, vendor_id=vendor_id, status=status)
    row["total_invoice_value"] = str(row["total_invoice_value"])
    row["open_discrepancy_value"] = str(row["open_discrepancy_value"])
    return row


def get_vendor_spend_service(
    db: Session,
    *,
    date_from: datetime.date | None = None,
    date_to: datetime.date | None = None,
    vendor_id: int | None = None,
) -> list[dict]:
    rows = fetch_vendor_spend(db, date_from=date_from, date_to=date_to, vendor_id=vendor_id)
    for r in rows:
        r["spend"] = str(r["spend"])
        r["share_pct"] = float(r["share_pct"])
        r["rank"] = int(r["rank"])
    return rows


def get_monthly_trends_service(
    db: Session,
    *,
    date_from: datetime.date | None = None,
    date_to: datetime.date | None = None,
    vendor_id: int | None = None,
) -> list[dict]:
    rows = fetch_monthly_trends(db, date_from=date_from, date_to=date_to, vendor_id=vendor_id)
    for r in rows:
        r["invoice_value"] = str(r["invoice_value"])
        if r["mom_change_pct"] is not None:
            r["mom_change_pct"] = float(r["mom_change_pct"])
    return rows


def get_discrepancy_distribution_service(
    db: Session,
    *,
    date_from: datetime.date | None = None,
    date_to: datetime.date | None = None,
    vendor_id: int | None = None,
) -> list[dict]:
    rows = fetch_discrepancy_distribution(db, date_from=date_from, date_to=date_to, vendor_id=vendor_id)
    for r in rows:
        r["amount"] = str(r["amount"])
    return rows


def get_recent_activity_service(
    db: Session,
    *,
    limit: int = 15,
    date_from: datetime.date | None = None,
    date_to: datetime.date | None = None,
) -> list[dict]:
    return fetch_recent_activity(db, limit=limit, date_from=date_from, date_to=date_to)


def get_vendor_discrepancy_rates_service(
    db: Session,
    *,
    date_from: datetime.date | None = None,
    date_to: datetime.date | None = None,
) -> list[dict]:
    rows = fetch_vendor_discrepancy_rates(db, date_from=date_from, date_to=date_to)
    for r in rows:
        r["flagged_rate"] = float(r["flagged_rate"])
        r["percent_rank"] = float(r["percent_rank"])
    return rows


def get_pending_approvals_aging_service(
    db: Session,
    *,
    date_from: datetime.date | None = None,
    date_to: datetime.date | None = None,
    vendor_id: int | None = None,
) -> list[dict]:
    return fetch_pending_approvals_aging(db, date_from=date_from, date_to=date_to, vendor_id=vendor_id)


def get_duplicate_report_service(
    db: Session,
    *,
    vendor_id: int | None = None,
    date_from: datetime.date | None = None,
    date_to: datetime.date | None = None,
) -> list[dict]:
    rows = fetch_duplicate_report(db, vendor_id=vendor_id, date_from=date_from, date_to=date_to)
    for r in rows:
        r["total_amount"] = str(r["total_amount"])
    return rows


def get_reconciliation_settings_service(db: Session) -> dict:
    s = db.get(ReconciliationSettings, 1)
    if s is None:
        s = ReconciliationSettings(
            id=1,
            price_tolerance_pct=Decimal("1.000"),
            price_tolerance_abs=Decimal("0"),
            qty_tolerance_units=Decimal("0"),
            amount_tolerance=Decimal("0.01"),
            duplicate_window_days=7,
        )
        db.add(s)
        db.commit()
        db.refresh(s)
    return {
        "price_tolerance_pct": str(s.price_tolerance_pct),
        "price_tolerance_abs": str(s.price_tolerance_abs),
        "qty_tolerance_units": str(s.qty_tolerance_units),
        "amount_tolerance": str(s.amount_tolerance),
        "duplicate_window_days": s.duplicate_window_days,
        "updated_by": s.updated_by,
        "updated_at": s.updated_at,
    }


def update_reconciliation_settings_service(
    db: Session, payload: ReconciliationSettingsUpdate, *, actor_user_id: int
) -> dict:
    s = db.get(ReconciliationSettings, 1)
    if s is None:
        s = ReconciliationSettings(id=1)
        db.add(s)
        db.flush()

    before = {
        "price_tolerance_pct": str(s.price_tolerance_pct),
        "price_tolerance_abs": str(s.price_tolerance_abs),
        "qty_tolerance_units": str(s.qty_tolerance_units),
        "amount_tolerance": str(s.amount_tolerance),
        "duplicate_window_days": s.duplicate_window_days,
    }
    data = payload.model_dump(exclude_unset=True)
    for field, val in data.items():
        if val is not None:
            setattr(s, field, int(val) if field == "duplicate_window_days" else Decimal(val))
    s.updated_by = actor_user_id
    db.flush()

    append_audit_log(
        db,
        entity_type="reconciliation_settings",
        entity_id=1,
        action="SETTINGS_UPDATED",
        actor_user_id=actor_user_id,
        before=before,
        after=data,
    )
    db.commit()
    db.refresh(s)
    return get_reconciliation_settings_service(db)


def apply_reconciliation_settings_service(db: Session, *, actor_user_id: int) -> dict:
    """Re-reconcile all non-terminal invoices, ordered by PO then (invoice_date, id)."""
    po_ids = list(
        db.scalars(
            select(Invoice.po_id)
            .where(Invoice.status.notin_(["APPROVED", "REJECTED"]))
            .distinct()
            .order_by(Invoice.po_id.asc())
        ).all()
    )
    reconciled_count = 0
    for po_id in po_ids:
        lock_po(db, int(po_id))
        runs = reconcile_po_invoices(
            db, int(po_id), trigger_reason="MANUAL", triggered_by_user_id=actor_user_id
        )
        reconciled_count += len(runs)
    db.commit()
    return {"po_count": len(po_ids), "reconciled_invoices": reconciled_count}
