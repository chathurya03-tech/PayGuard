"""Exception management API routes."""
from __future__ import annotations

import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import CurrentUser
from app.schemas.common import SuccessResponse
from app.schemas.exceptions import ExceptionListItem, ExceptionSummary, ReviewRequest
from app.schemas.invoices import DiscrepancyResponse
from app.services.exception_service import (
    get_exception_summary_service,
    list_exceptions_service,
    review_discrepancy_service,
)

router = APIRouter(tags=["exceptions"])


@router.get("/exceptions", response_model=SuccessResponse[list[ExceptionListItem]])
def list_exceptions(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    date_from: datetime.date | None = Query(default=None),
    date_to: datetime.date | None = Query(default=None),
    vendor_id: int | None = Query(default=None),
    kind: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    review_state: str | None = Query(default=None),
):
    items = list_exceptions_service(
        db,
        date_from=date_from,
        date_to=date_to,
        vendor_id=vendor_id,
        kind=kind,
        severity=severity,
        review_state=review_state,
    )
    return {"data": items}


@router.get("/exceptions/summary", response_model=SuccessResponse[ExceptionSummary])
def get_exception_summary(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    return {"data": get_exception_summary_service(db)}


@router.post("/discrepancies/{discrepancy_id}/review", response_model=SuccessResponse[DiscrepancyResponse])
@router.post("/exceptions/discrepancies/{discrepancy_id}/review", response_model=SuccessResponse[DiscrepancyResponse])
def review_discrepancy(
    discrepancy_id: int,
    payload: ReviewRequest,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    return {
        "data": review_discrepancy_service(
            db, discrepancy_id, note=payload.note, actor_user_id=current_user["id"]
        )
    }
