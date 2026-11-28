"""Reconciliation settings API routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import ApproverUser, CurrentUser
from app.schemas.common import SuccessResponse
from app.schemas.reports import ReconciliationSettingsResponse, ReconciliationSettingsUpdate
from app.services.report_service import (
    apply_reconciliation_settings_service,
    get_reconciliation_settings_service,
    update_reconciliation_settings_service,
)

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("/reconciliation", response_model=SuccessResponse[ReconciliationSettingsResponse])
def get_reconciliation_settings(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    return {"data": get_reconciliation_settings_service(db)}


@router.put("/reconciliation", response_model=SuccessResponse[ReconciliationSettingsResponse])
@router.patch("/reconciliation", response_model=SuccessResponse[ReconciliationSettingsResponse])
def update_reconciliation_settings(
    payload: ReconciliationSettingsUpdate,
    current_user: ApproverUser,
    db: Session = Depends(get_db),
):
    return {"data": update_reconciliation_settings_service(db, payload, actor_user_id=current_user["id"])}


@router.post("/reconciliation/apply", response_model=SuccessResponse[dict])
def apply_reconciliation_settings(
    current_user: ApproverUser,
    db: Session = Depends(get_db),
):
    return {"data": apply_reconciliation_settings_service(db, actor_user_id=current_user["id"])}
