"""Invoice, reconciliation, approval, rejection, and notes service."""
from __future__ import annotations

import datetime
from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import (
    AppError,
    ApprovalBlockedError,
    DuplicateResourceError,
    InvalidTransitionError,
    NotFoundError,
)
from app.models.models import Approval, InvestigationNote, Invoice, InvoiceItem
from app.reconciliation.engine import reconcile_po_invoices, run_reconciliation
from app.repositories.audit import append_audit_log, list_entity_audit_logs
from app.repositories.goods_receipts import list_grns_for_po
from app.repositories.invoices import (
    get_invoice_by_id,
    get_invoice_by_number_and_vendor,
    get_latest_run,
    list_invoices,
    list_notes,
    list_runs,
)
from app.repositories.locks import lock_invoice_context, lock_po
from app.repositories.vendors import get_vendor_by_id
from app.schemas.invoices import ApproveRequest, InvoiceCreate, RejectRequest


def list_invoices_service(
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
) -> tuple[list[dict], int]:
    rows, total = list_invoices(
        db,
        status=status,
        vendor_id=vendor_id,
        po_id=po_id,
        date_from=date_from,
        date_to=date_to,
        search=search,
        page=page,
        page_size=page_size,
    )
    for r in rows:
        r["subtotal"] = str(r["subtotal"])
        r["tax_amount"] = str(r["tax_amount"])
        r["total_amount"] = str(r["total_amount"])
    return rows, total


def create_invoice_service(
    db: Session, payload: InvoiceCreate, *, actor_user_id: int, auto_reconcile: bool = True
) -> dict:
    vendor = get_vendor_by_id(db, payload.vendor_id)
    if vendor is None:
        raise NotFoundError(f"Vendor {payload.vendor_id} not found")

    if payload.invoice_date > datetime.date.today():
        raise AppError("INVALID_DATE", "invoice_date cannot be in the future", 422)
    if payload.due_date and payload.due_date < payload.invoice_date:
        raise AppError("INVALID_DATE", "due_date cannot be before invoice_date", 422)

    # Lock PO first (global lock order)
    po = lock_po(db, payload.po_id)

    if get_invoice_by_number_and_vendor(db, payload.vendor_id, payload.invoice_number.strip()) is not None:
        raise DuplicateResourceError(
            f"Invoice '{payload.invoice_number}' already exists for vendor {payload.vendor_id}"
        )

    invoice = Invoice(
        invoice_number=payload.invoice_number.strip(),
        vendor_id=payload.vendor_id,
        po_id=po.id,
        invoice_date=payload.invoice_date,
        due_date=payload.due_date,
        subtotal=Decimal(payload.subtotal),
        tax_amount=Decimal(payload.tax_amount),
        total_amount=Decimal(payload.total_amount),
        status="PENDING",
        notes=payload.notes,
        created_by=actor_user_id,
    )
    db.add(invoice)
    db.flush()

    seen_lines = set()
    seen_po_items = set()
    for item_in in payload.items:
        if item_in.line_no in seen_lines:
            db.rollback()
            raise AppError("DUPLICATE_LINE_NO", f"Duplicate line_no {item_in.line_no}", 422)
        seen_lines.add(item_in.line_no)
        if item_in.po_item_id is not None:
            if item_in.po_item_id in seen_po_items:
                db.rollback()
                raise AppError("DUPLICATE_PO_ITEM", f"Duplicate po_item_id {item_in.po_item_id}", 422)
            seen_po_items.add(item_in.po_item_id)

        db.add(
            InvoiceItem(
                invoice_id=invoice.id,
                line_no=item_in.line_no,
                po_item_id=item_in.po_item_id,
                description=item_in.description,
                quantity=Decimal(item_in.quantity),
                unit_price=Decimal(item_in.unit_price),
                line_total=Decimal(item_in.line_total),
            )
        )

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateResourceError("Invoice creation violates unique or integrity constraints") from exc

    append_audit_log(
        db,
        entity_type="invoice",
        entity_id=invoice.id,
        action="INVOICE_CREATED",
        actor_user_id=actor_user_id,
        after={
            "invoice_number": invoice.invoice_number,
            "vendor_id": invoice.vendor_id,
            "po_id": invoice.po_id,
            "total_amount": str(invoice.total_amount),
        },
    )

    if auto_reconcile:
        run_reconciliation(db, invoice.id, trigger_reason="INVOICE_CREATED", triggered_by_user_id=actor_user_id)
        reconcile_po_invoices(
            db,
            po.id,
            trigger_reason="SIBLING_INVOICE_CHANGED",
            triggered_by_user_id=actor_user_id,
            exclude_invoice_id=invoice.id,
        )

    db.commit()
    return get_invoice_detail_service(db, invoice.id, user_role="approver")


def _format_discrepancy(d) -> dict:
    return {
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


def evaluate_approval_eligibility(db: Session, invoice_id: int) -> tuple[bool, list[dict]]:
    """Compute whether *invoice_id* is eligible for normal (non-override) approval."""
    latest_run = get_latest_run(db, invoice_id)
    if latest_run is None:
        return False, [{"code": "NOT_RECONCILED", "message": "Invoice has not been reconciled yet."}]

    blocking = []
    for d in latest_run.discrepancies:
        if d.severity == "CRITICAL":
            blocking.append(
                {
                    "id": d.id,
                    "kind": d.kind,
                    "severity": d.severity,
                    "message": d.message,
                    "resolution_status": d.resolution_status,
                }
            )
        elif d.severity == "WARNING" and d.resolution_status == "OPEN":
            blocking.append(
                {
                    "id": d.id,
                    "kind": d.kind,
                    "severity": d.severity,
                    "message": d.message,
                    "resolution_status": d.resolution_status,
                }
            )
    return len(blocking) == 0, blocking


def get_invoice_detail_service(db: Session, invoice_id: int, *, user_role: str = "analyst") -> dict:
    invoice = get_invoice_by_id(db, invoice_id)
    if invoice is None:
        raise NotFoundError(f"Invoice {invoice_id} not found")

    latest_run = get_latest_run(db, invoice_id)
    grns = list_grns_for_po(db, invoice.po_id)

    open_critical = 0
    open_warning = 0
    has_any_critical = False
    discrepancies_out = []
    line_comparison_out = []

    if latest_run is not None:
        item_desc_map = {item.id: item.description for item in invoice.items}
        for d in sorted(latest_run.discrepancies, key=lambda x: (x.severity, x.id)):
            if d.severity == "CRITICAL":
                has_any_critical = True
            if d.resolution_status == "OPEN":
                if d.severity == "CRITICAL":
                    open_critical += 1
                else:
                    open_warning += 1
            discrepancies_out.append(_format_discrepancy(d))

        for lr in sorted(latest_run.line_results, key=lambda x: x.invoice_item_id):
            line_comparison_out.append(
                {
                    "invoice_item_id": lr.invoice_item_id,
                    "po_item_id": lr.po_item_id,
                    "ordered_qty": str(lr.ordered_qty or "0"),
                    "received_qty_to_date": str(lr.received_qty_to_date or "0"),
                    "prior_invoiced_qty": str(lr.prior_invoiced_qty or "0"),
                    "invoiced_qty": str(lr.invoiced_qty or "0"),
                    "allowed_qty": str(lr.allowed_qty or "0"),
                    "po_unit_price": str(lr.po_unit_price or "0"),
                    "invoice_unit_price": str(lr.invoice_unit_price or "0"),
                    "expected_line_total": str(lr.expected_line_total or "0"),
                    "invoice_line_total": str(lr.invoice_line_total or "0"),
                    "variance_amount": str(lr.variance_amount or "0"),
                    "line_status": lr.line_status,
                    "description": item_desc_map.get(lr.invoice_item_id),
                }
            )

    available_actions: list[str] = ["ADD_NOTE", "INVESTIGATE_AI"]
    if invoice.status in ("PENDING", "MATCHED", "FLAGGED"):
        available_actions.append("RECONCILE")
        if user_role == "approver":
            available_actions.append("REJECT")
            if invoice.status in ("MATCHED", "FLAGGED"):
                if not has_any_critical and open_warning == 0:
                    available_actions.append("APPROVE")
                elif has_any_critical:
                    available_actions.append("APPROVE_OVERRIDE")

    approval_out = None
    if invoice.approval is not None:
        approval_out = {
            "id": invoice.approval.id,
            "decision": invoice.approval.decision,
            "decided_by": invoice.approval.decided_by,
            "reason": invoice.approval.reason,
            "is_override": invoice.approval.is_override,
            "override_reason": invoice.approval.override_reason,
            "decided_at": invoice.approval.decided_at.isoformat(),
        }

    notes_out = list_notes(db, invoice_id)
    audit_logs = list_entity_audit_logs(db, "invoice", invoice_id)

    return {
        "invoice": {
            "id": invoice.id,
            "invoice_number": invoice.invoice_number,
            "vendor_id": invoice.vendor_id,
            "vendor_name": invoice.vendor.name if invoice.vendor else None,
            "po_id": invoice.po_id,
            "po_number": invoice.purchase_order.po_number if invoice.purchase_order else None,
            "invoice_date": invoice.invoice_date,
            "due_date": invoice.due_date,
            "subtotal": str(invoice.subtotal),
            "tax_amount": str(invoice.tax_amount),
            "total_amount": str(invoice.total_amount),
            "status": invoice.status,
            "notes": invoice.notes,
            "created_at": invoice.created_at,
            "open_critical_count": open_critical,
            "open_warning_count": open_warning,
        },
        "vendor": invoice.vendor,
        "po_summary": {
            "id": invoice.purchase_order.id,
            "po_number": invoice.purchase_order.po_number,
            "status": invoice.purchase_order.status,
            "order_date": invoice.purchase_order.order_date.isoformat(),
            "total_amount": str(invoice.purchase_order.total_amount),
        } if invoice.purchase_order else {},
        "grns": [
            {
                "id": g.id,
                "grn_number": g.grn_number,
                "receipt_date": g.receipt_date.isoformat(),
                "item_count": len(g.items),
                "total_received_qty": str(sum(i.received_quantity for i in g.items)),
            }
            for g in grns
        ],
        "line_comparison": line_comparison_out,
        "discrepancies": discrepancies_out,
        "approval": approval_out,
        "available_actions": available_actions,
        "notes": notes_out,
        "audit_logs": [
            {
                "id": a.id,
                "action": a.action,
                "actor_user_id": a.actor_user_id,
                "actor_type": a.actor_type,
                "before": a.before,
                "after": a.after,
                "metadata": a.metadata_,
                "created_at": a.created_at.isoformat(),
            }
            for a in audit_logs
        ],
    }


def reconcile_invoice_service(db: Session, invoice_id: int, *, actor_user_id: int) -> dict:
    _, invoice = lock_invoice_context(db, invoice_id)
    if invoice.status in ("APPROVED", "REJECTED"):
        raise InvalidTransitionError(f"Cannot re-reconcile an invoice in {invoice.status} status")

    run = run_reconciliation(db, invoice_id, trigger_reason="MANUAL", triggered_by_user_id=actor_user_id)
    db.commit()
    return {
        "id": run.id,
        "invoice_id": run.invoice_id,
        "run_number": run.run_number,
        "trigger_reason": run.trigger_reason,
        "result_status": run.result_status,
        "critical_count": run.critical_count,
        "warning_count": run.warning_count,
        "total_discrepancy_amount": str(run.total_discrepancy_amount),
        "created_at": run.created_at,
    }


def list_reconciliation_runs_service(db: Session, invoice_id: int) -> list[dict]:
    invoice = get_invoice_by_id(db, invoice_id)
    if invoice is None:
        raise NotFoundError(f"Invoice {invoice_id} not found")
    runs = list_runs(db, invoice_id)
    return [
        {
            "id": r.id,
            "invoice_id": r.invoice_id,
            "run_number": r.run_number,
            "trigger_reason": r.trigger_reason,
            "result_status": r.result_status,
            "critical_count": r.critical_count,
            "warning_count": r.warning_count,
            "total_discrepancy_amount": str(r.total_discrepancy_amount),
            "created_at": r.created_at,
        }
        for r in runs
    ]


def mark_all_reviewed_service(db: Session, invoice_id: int, *, actor_user_id: int) -> dict:
    _, invoice = lock_invoice_context(db, invoice_id)
    if invoice.status != "FLAGGED":
        raise InvalidTransitionError("Only FLAGGED invoices can have discrepancies marked reviewed")

    latest_run = get_latest_run(db, invoice_id)
    if latest_run is None:
        raise NotFoundError("No reconciliation run found for invoice")

    now = datetime.datetime.now(datetime.timezone.utc)
    reviewed_ids = []
    for d in latest_run.discrepancies:
        if d.resolution_status == "OPEN":
            d.resolution_status = "REVIEWED"
            d.reviewed_by = actor_user_id
            d.reviewed_at = now
            reviewed_ids.append(d.id)

    if reviewed_ids:
        append_audit_log(
            db,
            entity_type="invoice",
            entity_id=invoice_id,
            action="DISCREPANCY_REVIEWED",
            actor_user_id=actor_user_id,
            after={"reviewed_discrepancy_ids": reviewed_ids},
        )
    db.commit()
    return get_invoice_detail_service(db, invoice_id, user_role="approver")


def approve_invoice_service(
    db: Session, invoice_id: int, payload: ApproveRequest, *, actor_user_id: int
) -> dict:
    _, invoice = lock_invoice_context(db, invoice_id)
    if invoice.status in ("APPROVED", "REJECTED"):
        raise InvalidTransitionError(f"Invoice is already {invoice.status}")
    if invoice.status not in ("MATCHED", "FLAGGED"):
        raise InvalidTransitionError(f"Invoice in {invoice.status} status cannot be approved directly")

    # Force a fresh reconciliation inside the transaction before gating
    latest_run = run_reconciliation(
        db, invoice_id, trigger_reason="PRE_APPROVAL_CHECK", triggered_by_user_id=actor_user_id, force_new_run=True
    )

    critical_discs = [d for d in latest_run.discrepancies if d.severity == "CRITICAL"]
    unreviewed_warnings = [
        d for d in latest_run.discrepancies
        if d.severity == "WARNING" and d.resolution_status == "OPEN"
    ]

    if critical_discs:
        if not payload.override:
            raise ApprovalBlockedError(
                f"Cannot approve invoice with {len(critical_discs)} CRITICAL discrepancies without an audited override.",
                details={
                    "blocking_discrepancies": [_format_discrepancy(d) for d in critical_discs],
                },
            )
        if not payload.override_reason or len(payload.override_reason.strip()) < 20:
            raise AppError(
                "OVERRIDE_REASON_REQUIRED",
                "override_reason must be at least 20 characters when override=True",
                422,
            )
    elif unreviewed_warnings and not payload.override:
        raise ApprovalBlockedError(
            f"Cannot approve invoice with {len(unreviewed_warnings)} unreviewed WARNING discrepancies.",
            details={
                "blocking_discrepancies": [_format_discrepancy(d) for d in unreviewed_warnings],
            },
        )

    prev_status = invoice.status
    invoice.status = "APPROVED"
    approval = Approval(
        invoice_id=invoice.id,
        decision="APPROVED",
        decided_by=actor_user_id,
        reason=payload.comment,
        is_override=payload.override,
        override_reason=payload.override_reason.strip() if payload.override_reason else None,
    )
    db.add(approval)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise InvalidTransitionError("Invoice already has a terminal approval decision") from exc

    append_audit_log(
        db,
        entity_type="invoice",
        entity_id=invoice.id,
        action="INVOICE_APPROVED_WITH_OVERRIDE" if payload.override else "INVOICE_APPROVED",
        actor_user_id=actor_user_id,
        before={"status": prev_status},
        after={"status": "APPROVED", "is_override": payload.override},
        metadata={"override_reason": approval.override_reason, "comment": payload.comment},
    )
    db.commit()
    return get_invoice_detail_service(db, invoice_id, user_role="approver")


def reject_invoice_service(
    db: Session, invoice_id: int, payload: RejectRequest, *, actor_user_id: int
) -> dict:
    po, invoice = lock_invoice_context(db, invoice_id)
    if invoice.status in ("APPROVED", "REJECTED"):
        raise InvalidTransitionError(f"Invoice is already {invoice.status}")

    prev_status = invoice.status
    invoice.status = "REJECTED"
    approval = Approval(
        invoice_id=invoice.id,
        decision="REJECTED",
        decided_by=actor_user_id,
        reason=payload.reason.strip(),
        is_override=False,
    )
    db.add(approval)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise InvalidTransitionError("Invoice already has a terminal decision") from exc

    append_audit_log(
        db,
        entity_type="invoice",
        entity_id=invoice.id,
        action="INVOICE_REJECTED",
        actor_user_id=actor_user_id,
        before={"status": prev_status},
        after={"status": "REJECTED"},
        metadata={"reason": approval.reason},
    )

    reconcile_po_invoices(
        db,
        po.id,
        trigger_reason="SIBLING_INVOICE_CHANGED",
        triggered_by_user_id=actor_user_id,
        exclude_invoice_id=invoice.id,
    )

    db.commit()
    return get_invoice_detail_service(db, invoice_id, user_role="approver")


def add_investigation_note_service(
    db: Session, invoice_id: int, body: str, *, discrepancy_id: int | None = None, actor_user_id: int
) -> dict:
    invoice = get_invoice_by_id(db, invoice_id)
    if invoice is None:
        raise NotFoundError(f"Invoice {invoice_id} not found")

    note = InvestigationNote(
        invoice_id=invoice_id,
        discrepancy_id=discrepancy_id,
        author_id=actor_user_id,
        body=body.strip(),
    )
    db.add(note)
    db.flush()
    append_audit_log(
        db,
        entity_type="invoice",
        entity_id=invoice_id,
        action="NOTE_ADDED",
        actor_user_id=actor_user_id,
        after={"note_id": note.id, "discrepancy_id": discrepancy_id},
    )
    db.commit()
    return {
        "id": note.id,
        "invoice_id": note.invoice_id,
        "discrepancy_id": note.discrepancy_id,
        "author_id": note.author_id,
        "body": note.body,
        "created_at": note.created_at,
    }
