"""Reconciliation orchestrator: fetches facts, runs pure rules, persists idempotently."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import NotFoundError
from app.models.models import (
    Discrepancy,
    Invoice,
    ReconciliationLineResult,
    ReconciliationRun,
    ReconciliationSettings,
)
from app.reconciliation.facts import ReconciliationSettingsSnapshot, fetch_reconciliation_facts
from app.reconciliation.rules import evaluate_reconciliation
from app.repositories.audit import append_audit_log
from app.repositories.locks import lock_po_invoices


def _load_settings(db: Session) -> ReconciliationSettingsSnapshot:
    s = db.get(ReconciliationSettings, 1)
    if s is None:
        return ReconciliationSettingsSnapshot(
            price_tolerance_pct=Decimal("1.000"),
            price_tolerance_abs=Decimal("0"),
            qty_tolerance_units=Decimal("0"),
            amount_tolerance=Decimal("0.01"),
            duplicate_window_days=7,
        )
    return ReconciliationSettingsSnapshot(
        price_tolerance_pct=s.price_tolerance_pct,
        price_tolerance_abs=s.price_tolerance_abs,
        qty_tolerance_units=s.qty_tolerance_units,
        amount_tolerance=s.amount_tolerance,
        duplicate_window_days=s.duplicate_window_days,
    )


def _compute_facts_hash(header: Any, lines: list[Any], settings: ReconciliationSettingsSnapshot) -> str:
    payload = {
        "header": asdict(header),
        "lines": [asdict(ln) for ln in lines],
        "settings": asdict(settings),
    }
    canonical = json.dumps(payload, default=str, sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def run_reconciliation(
    db: Session,
    invoice_id: int,
    *,
    trigger_reason: str = "MANUAL",
    triggered_by_user_id: int | None = None,
    force_new_run: bool = False,
) -> ReconciliationRun:
    """Execute deterministic 3-way reconciliation for *invoice_id*.

    Caller must already hold the PO lock and invoice row lock in the active transaction.
    If *facts_hash* matches the latest run (and force_new_run is False), returns the existing run.
    """
    invoice = db.get(Invoice, invoice_id)
    if invoice is None:
        raise NotFoundError(f"Invoice {invoice_id} not found")

    settings = _load_settings(db)
    header, lines = fetch_reconciliation_facts(db, invoice_id)
    facts_hash = _compute_facts_hash(header, lines, settings)

    prev_run = db.scalar(
        select(ReconciliationRun)
        .where(ReconciliationRun.invoice_id == invoice_id)
        .order_by(ReconciliationRun.run_number.desc())
        .limit(1)
    )

    if prev_run is not None and prev_run.facts_hash == facts_hash and not force_new_run:
        return prev_run

    reviewed_by_fp: dict[str, tuple[int | None, Any]] = {}
    if prev_run is not None:
        prev_discs = db.scalars(
            select(Discrepancy).where(
                Discrepancy.run_id == prev_run.id,
                Discrepancy.resolution_status == "REVIEWED",
            )
        ).all()
        for pd in prev_discs:
            reviewed_by_fp[pd.fingerprint] = (pd.reviewed_by, pd.reviewed_at)

    outcome = evaluate_reconciliation(header, lines, settings)
    next_run_number = (prev_run.run_number + 1) if prev_run else 1

    settings_snapshot = {
        "price_tolerance_pct": str(settings.price_tolerance_pct),
        "price_tolerance_abs": str(settings.price_tolerance_abs),
        "qty_tolerance_units": str(settings.qty_tolerance_units),
        "amount_tolerance": str(settings.amount_tolerance),
        "duplicate_window_days": settings.duplicate_window_days,
    }

    run = ReconciliationRun(
        invoice_id=invoice_id,
        run_number=next_run_number,
        trigger_reason=trigger_reason,
        triggered_by_user_id=triggered_by_user_id,
        result_status=outcome.result_status,
        critical_count=outcome.critical_count,
        warning_count=outcome.warning_count,
        total_discrepancy_amount=outcome.total_discrepancy_amount,
        settings_snapshot=settings_snapshot,
        facts_hash=facts_hash,
    )
    db.add(run)
    db.flush()

    for lr in outcome.line_results:
        db.add(
            ReconciliationLineResult(
                run_id=run.id,
                invoice_item_id=lr.invoice_item_id,
                po_item_id=lr.po_item_id,
                ordered_qty=lr.ordered_qty,
                received_qty_to_date=lr.received_qty_to_date,
                prior_invoiced_qty=lr.prior_invoiced_qty,
                invoiced_qty=lr.invoiced_qty,
                allowed_qty=lr.allowed_qty,
                po_unit_price=lr.po_unit_price,
                invoice_unit_price=lr.invoice_unit_price,
                expected_line_total=lr.expected_line_total,
                invoice_line_total=lr.invoice_line_total,
                variance_amount=lr.variance_amount,
                line_status=lr.line_status,
            )
        )

    for d in outcome.discrepancies:
        rev_info = reviewed_by_fp.get(d.fingerprint)
        db.add(
            Discrepancy(
                run_id=run.id,
                invoice_id=invoice_id,
                invoice_item_id=d.invoice_item_id,
                po_item_id=d.po_item_id,
                kind=d.kind,
                severity=d.severity,
                expected_value=d.expected_value,
                actual_value=d.actual_value,
                amount_impact=d.amount_impact,
                message=d.message,
                related_invoice_id=d.related_invoice_id,
                fingerprint=d.fingerprint,
                resolution_status="REVIEWED" if rev_info else "OPEN",
                reviewed_by=rev_info[0] if rev_info else None,
                reviewed_at=rev_info[1] if rev_info else None,
            )
        )

    prev_status = invoice.status
    if invoice.status not in ("APPROVED", "REJECTED"):
        invoice.status = outcome.result_status

    append_audit_log(
        db,
        entity_type="invoice",
        entity_id=invoice_id,
        action="RECONCILED",
        actor_user_id=triggered_by_user_id,
        actor_type="USER" if triggered_by_user_id else "SYSTEM",
        before={"status": prev_status},
        after={
            "status": invoice.status,
            "run_number": next_run_number,
            "result_status": outcome.result_status,
            "critical_count": outcome.critical_count,
            "warning_count": outcome.warning_count,
        },
        metadata={"trigger_reason": trigger_reason},
    )
    db.flush()
    return run


def reconcile_po_invoices(
    db: Session,
    po_id: int,
    *,
    trigger_reason: str,
    triggered_by_user_id: int | None = None,
    exclude_invoice_id: int | None = None,
) -> list[ReconciliationRun]:
    """Re-reconcile all non-terminal invoices on *po_id* in (invoice_date, id) order.

    Acquires invoice row locks in id order (caller must already hold PO lock).
    """
    locked_invoices = lock_po_invoices(db, po_id)
    ordered = sorted(locked_invoices, key=lambda inv: (inv.invoice_date, inv.id))
    runs: list[ReconciliationRun] = []
    for inv in ordered:
        if exclude_invoice_id is not None and inv.id == exclude_invoice_id:
            continue
        if inv.status == "PENDING" and trigger_reason != "GRN_RECORDED":
            continue
        runs.append(
            run_reconciliation(
                db,
                inv.id,
                trigger_reason=trigger_reason,
                triggered_by_user_id=triggered_by_user_id,
            )
        )
    return runs
