"""Exception management service."""
from __future__ import annotations

import datetime

from sqlalchemy.orm import Session

from app.errors import InvalidTransitionError, NotFoundError
from app.models.models import InvestigationNote
from app.repositories.audit import append_audit_log
from app.repositories.exceptions import (
    get_current_discrepancies_for_invoices,
    get_discrepancy_by_id,
    get_exception_summary,
    list_open_exceptions,
)
from app.repositories.invoices import get_latest_run
from app.repositories.locks import lock_invoice_context


def list_exceptions_service(
    db: Session,
    *,
    date_from: datetime.date | None = None,
    date_to: datetime.date | None = None,
    vendor_id: int | None = None,
    kind: str | None = None,
    severity: str | None = None,
    review_state: str | None = None,
) -> list[dict]:
    rows = list_open_exceptions(
        db,
        date_from=date_from,
        date_to=date_to,
        vendor_id=vendor_id,
        kind=kind,
        severity=severity,
        review_state=review_state,
    )
    invoice_ids = [int(r["invoice_id"]) for r in rows]
    disc_map = get_current_discrepancies_for_invoices(db, invoice_ids)

    items = []
    for r in rows:
        inv_id = int(r["invoice_id"])
        discs = disc_map.get(inv_id, [])
        items.append(
            {
                "invoice_id": inv_id,
                "invoice_number": r["invoice_number"],
                "vendor_name": r["vendor_name"],
                "po_number": r["po_number"],
                "invoice_date": r["invoice_date"],
                "total_amount": str(r["total_amount"]),
                "status": r["status"],
                "discrepancies": [
                    {
                        "id": d.id,
                        "run_id": d.run_id,
                        "invoice_id": d.invoice_id,
                        "invoice_item_id": d.invoice_item_id,
                        "po_item_id": d.po_item_id,
                        "kind": d.kind,
                        "severity": d.severity,
                        "expected_value": str(d.expected_value) if d.expected_value is not None else "0",
                        "actual_value": str(d.actual_value) if d.actual_value is not None else "0",
                        "amount_impact": str(d.amount_impact),
                        "message": d.message,
                        "related_invoice_id": d.related_invoice_id,
                        "fingerprint": d.fingerprint,
                        "resolution_status": d.resolution_status,
                        "reviewed_by": d.reviewed_by,
                        "reviewed_at": d.reviewed_at,
                    }
                    for d in discs
                ],
            }
        )
    return items


def get_exception_summary_service(db: Session) -> dict:
    return get_exception_summary(db)


def review_discrepancy_service(
    db: Session, discrepancy_id: int, *, note: str | None, actor_user_id: int
) -> dict:
    disc = get_discrepancy_by_id(db, discrepancy_id)
    if disc is None:
        raise NotFoundError(f"Discrepancy {discrepancy_id} not found")

    _, invoice = lock_invoice_context(db, disc.invoice_id)
    if invoice.status != "FLAGGED":
        raise InvalidTransitionError("Discrepancy can only be reviewed when invoice is FLAGGED")

    latest_run = get_latest_run(db, invoice.id)
    if latest_run is None or disc.run_id != latest_run.id:
        raise InvalidTransitionError("Discrepancy does not belong to the invoice's current reconciliation run")

    prev_status = disc.resolution_status
    disc.resolution_status = "REVIEWED"
    disc.reviewed_by = actor_user_id
    disc.reviewed_at = datetime.datetime.now(datetime.timezone.utc)

    if note and note.strip():
        db.add(
            InvestigationNote(
                invoice_id=disc.invoice_id,
                discrepancy_id=disc.id,
                author_id=actor_user_id,
                body=note.strip(),
            )
        )

    append_audit_log(
        db,
        entity_type="invoice",
        entity_id=disc.invoice_id,
        action="DISCREPANCY_REVIEWED",
        actor_user_id=actor_user_id,
        before={"discrepancy_id": disc.id, "resolution_status": prev_status},
        after={"discrepancy_id": disc.id, "resolution_status": "REVIEWED"},
        metadata={"note": note},
    )
    db.commit()
    db.refresh(disc)
    return {
        "id": disc.id,
        "run_id": disc.run_id,
        "invoice_id": disc.invoice_id,
        "invoice_item_id": disc.invoice_item_id,
        "po_item_id": disc.po_item_id,
        "kind": disc.kind,
        "severity": disc.severity,
        "expected_value": str(disc.expected_value) if disc.expected_value is not None else "0",
        "actual_value": str(disc.actual_value) if disc.actual_value is not None else "0",
        "amount_impact": str(disc.amount_impact),
        "message": disc.message,
        "related_invoice_id": disc.related_invoice_id,
        "fingerprint": disc.fingerprint,
        "resolution_status": disc.resolution_status,
        "reviewed_by": disc.reviewed_by,
        "reviewed_at": disc.reviewed_at,
    }
