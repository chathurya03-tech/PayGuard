"""Reporting and analytics repository backed by SQL files."""
from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.repositories.sql_loader import load_sql


def fetch_dashboard_summary(
    db: Session,
    *,
    date_from: datetime.date | None = None,
    date_to: datetime.date | None = None,
    vendor_id: int | None = None,
    status: str | None = None,
) -> dict[str, Any]:
    row = db.execute(
        load_sql("dashboard_summary.sql"),
        {"date_from": date_from, "date_to": date_to, "vendor_id": vendor_id, "status": status},
    ).mappings().one()
    return dict(row)


def fetch_vendor_spend(
    db: Session,
    *,
    date_from: datetime.date | None = None,
    date_to: datetime.date | None = None,
    vendor_id: int | None = None,
) -> list[dict[str, Any]]:
    rows = db.execute(
        load_sql("vendor_spend.sql"),
        {"date_from": date_from, "date_to": date_to, "vendor_id": vendor_id},
    ).mappings().all()
    return [dict(r) for r in rows]


def fetch_monthly_trends(
    db: Session,
    *,
    date_from: datetime.date | None = None,
    date_to: datetime.date | None = None,
    vendor_id: int | None = None,
) -> list[dict[str, Any]]:
    rows = db.execute(
        load_sql("monthly_trends.sql"),
        {"date_from": date_from, "date_to": date_to, "vendor_id": vendor_id},
    ).mappings().all()
    return [dict(r) for r in rows]


def fetch_discrepancy_distribution(
    db: Session,
    *,
    date_from: datetime.date | None = None,
    date_to: datetime.date | None = None,
    vendor_id: int | None = None,
) -> list[dict[str, Any]]:
    rows = db.execute(
        load_sql("discrepancy_distribution.sql"),
        {"date_from": date_from, "date_to": date_to, "vendor_id": vendor_id},
    ).mappings().all()
    return [dict(r) for r in rows]


def fetch_recent_activity(
    db: Session,
    *,
    limit: int = 15,
    date_from: datetime.date | None = None,
    date_to: datetime.date | None = None,
) -> list[dict[str, Any]]:
    rows = db.execute(
        load_sql("recent_activity.sql"),
        {"limit": limit, "date_from": date_from, "date_to": date_to},
    ).mappings().all()
    return [dict(r) for r in rows]


def fetch_vendor_discrepancy_rates(
    db: Session,
    *,
    date_from: datetime.date | None = None,
    date_to: datetime.date | None = None,
) -> list[dict[str, Any]]:
    rows = db.execute(
        load_sql("vendor_discrepancy_rates.sql"),
        {"date_from": date_from, "date_to": date_to},
    ).mappings().all()
    return [dict(r) for r in rows]


def fetch_pending_approvals_aging(
    db: Session,
    *,
    date_from: datetime.date | None = None,
    date_to: datetime.date | None = None,
    vendor_id: int | None = None,
) -> list[dict[str, Any]]:
    rows = db.execute(
        load_sql("pending_approvals_aging.sql"),
        {"date_from": date_from, "date_to": date_to, "vendor_id": vendor_id},
    ).mappings().all()
    return [dict(r) for r in rows]


def fetch_duplicate_report(
    db: Session,
    *,
    vendor_id: int | None = None,
    date_from: datetime.date | None = None,
    date_to: datetime.date | None = None,
) -> list[dict[str, Any]]:
    rows = db.execute(
        load_sql("duplicate_report.sql"),
        {"vendor_id": vendor_id, "date_from": date_from, "date_to": date_to},
    ).mappings().all()
    return [dict(r) for r in rows]
