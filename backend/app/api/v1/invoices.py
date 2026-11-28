"""Invoice, reconciliation, approval, and notes API routes."""
from __future__ import annotations

import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import ApproverUser, CurrentUser
from app.repositories.audit import list_entity_audit_logs
from app.repositories.invoices import list_notes
from app.schemas.common import ListResponse, SuccessResponse
from app.schemas.invoices import (
    ApproveRequest,
    AuditLogResponse,
    InvoiceCreate,
    InvoiceDetailResponse,
    InvoiceResponse,
    NoteCreate,
    NoteResponse,
    ReconciliationRunResponse,
    RejectRequest,
)
from app.services.invoice_service import (
    add_investigation_note_service,
    approve_invoice_service,
    create_invoice_service,
    get_invoice_detail_service,
    list_invoices_service,
    list_reconciliation_runs_service,
    mark_all_reviewed_service,
    reconcile_invoice_service,
    reject_invoice_service,
)

router = APIRouter(prefix="/invoices", tags=["invoices"])


@router.get("", response_model=ListResponse[InvoiceResponse])
def list_invoices(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    status: str | None = Query(default=None),
    vendor_id: int | None = Query(default=None),
    po_id: int | None = Query(default=None),
    date_from: datetime.date | None = Query(default=None),
    date_to: datetime.date | None = Query(default=None),
    q: str | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    items, total = list_invoices_service(
        db,
        status=status,
        vendor_id=vendor_id,
        po_id=po_id,
        date_from=date_from,
        date_to=date_to,
        search=q or search,
        page=page,
        page_size=page_size,
    )
    return {"data": items, "meta": {"page": page, "page_size": page_size, "total": total}}


@router.post("", response_model=SuccessResponse[InvoiceDetailResponse], status_code=201)
def create_invoice(
    payload: InvoiceCreate,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    auto_reconcile: bool = Query(default=True),
):
    return {
        "data": create_invoice_service(
            db, payload, actor_user_id=current_user["id"], auto_reconcile=auto_reconcile
        )
    }


@router.get("/{invoice_id}", response_model=SuccessResponse[InvoiceDetailResponse])
def get_invoice(
    invoice_id: int,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    return {"data": get_invoice_detail_service(db, invoice_id, user_role=current_user["role"])}


@router.post("/{invoice_id}/reconcile", response_model=SuccessResponse[ReconciliationRunResponse])
def reconcile_invoice(
    invoice_id: int,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    return {"data": reconcile_invoice_service(db, invoice_id, actor_user_id=current_user["id"])}


@router.get("/{invoice_id}/reconciliation", response_model=SuccessResponse[dict])
def get_current_reconciliation(
    invoice_id: int,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    detail = get_invoice_detail_service(db, invoice_id, user_role=current_user["role"])
    return {
        "data": {
            "line_comparison": detail["line_comparison"],
            "discrepancies": detail["discrepancies"],
            "status": detail["invoice"]["status"],
        }
    }


@router.get("/{invoice_id}/reconciliation-runs", response_model=SuccessResponse[list[ReconciliationRunResponse]])
def list_reconciliation_runs(
    invoice_id: int,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    return {"data": list_reconciliation_runs_service(db, invoice_id)}


@router.post("/{invoice_id}/mark-reviewed", response_model=SuccessResponse[InvoiceDetailResponse])
def mark_all_reviewed(
    invoice_id: int,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    return {"data": mark_all_reviewed_service(db, invoice_id, actor_user_id=current_user["id"])}


@router.post("/{invoice_id}/approve", response_model=SuccessResponse[InvoiceDetailResponse])
def approve_invoice(
    invoice_id: int,
    payload: ApproveRequest,
    current_user: ApproverUser,
    db: Session = Depends(get_db),
):
    return {"data": approve_invoice_service(db, invoice_id, payload, actor_user_id=current_user["id"])}


@router.post("/{invoice_id}/reject", response_model=SuccessResponse[InvoiceDetailResponse])
def reject_invoice(
    invoice_id: int,
    payload: RejectRequest,
    current_user: ApproverUser,
    db: Session = Depends(get_db),
):
    return {"data": reject_invoice_service(db, invoice_id, payload, actor_user_id=current_user["id"])}


@router.get("/{invoice_id}/notes", response_model=SuccessResponse[list[NoteResponse]])
def get_notes(
    invoice_id: int,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    get_invoice_detail_service(db, invoice_id, user_role=current_user["role"])
    return {"data": list_notes(db, invoice_id)}


@router.post("/{invoice_id}/notes", response_model=SuccessResponse[NoteResponse], status_code=201)
def add_note(
    invoice_id: int,
    payload: NoteCreate,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    note = add_investigation_note_service(db, invoice_id, payload.body, actor_user_id=current_user["id"])
    note["author_name"] = current_user["full_name"]
    return {"data": note}


@router.get("/{invoice_id}/audit", response_model=SuccessResponse[list[AuditLogResponse]])
@router.get("/{invoice_id}/audit-logs", response_model=SuccessResponse[list[AuditLogResponse]])
def get_invoice_audit_logs(
    invoice_id: int,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    get_invoice_detail_service(db, invoice_id, user_role=current_user["role"])
    logs = list_entity_audit_logs(db, "invoice", invoice_id)
    return {
        "data": [
            {
                "id": a.id,
                "entity_type": a.entity_type,
                "entity_id": a.entity_id,
                "action": a.action,
                "actor_user_id": a.actor_user_id,
                "actor_type": a.actor_type,
                "before": a.before,
                "after": a.after,
                "metadata": a.metadata_,
                "created_at": a.created_at,
            }
            for a in logs
        ]
    }
