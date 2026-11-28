"""Dashboard & SQL analytics reporting API routes."""
from __future__ import annotations

import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import CurrentUser
from app.schemas.common import SuccessResponse
from app.schemas.reports import (
    DashboardSummary,
    DiscrepancyDistribution,
    DuplicateReport,
    MonthlyTrend,
    PendingApprovalAging,
    RecentActivity,
    VendorDiscrepancyRate,
    VendorSpend,
)
from app.services.report_service import (
    get_dashboard_summary_service,
    get_discrepancy_distribution_service,
    get_duplicate_report_service,
    get_monthly_trends_service,
    get_pending_approvals_aging_service,
    get_recent_activity_service,
    get_vendor_discrepancy_rates_service,
    get_vendor_spend_service,
)

router = APIRouter(tags=["reports"])


@router.get("/dashboard/summary", response_model=SuccessResponse[DashboardSummary])
@router.get("/reports/dashboard-summary", response_model=SuccessResponse[DashboardSummary])
def dashboard_summary(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    date_from: datetime.date | None = Query(default=None),
    date_to: datetime.date | None = Query(default=None),
    vendor_id: int | None = Query(default=None),
    status: str | None = Query(default=None),
):
    return {
        "data": get_dashboard_summary_service(
            db, date_from=date_from, date_to=date_to, vendor_id=vendor_id, status=status
        )
    }


@router.get("/dashboard/vendor-spend", response_model=SuccessResponse[list[VendorSpend]])
@router.get("/reports/vendor-spend", response_model=SuccessResponse[list[VendorSpend]])
def vendor_spend(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    date_from: datetime.date | None = Query(default=None),
    date_to: datetime.date | None = Query(default=None),
    vendor_id: int | None = Query(default=None),
):
    return {"data": get_vendor_spend_service(db, date_from=date_from, date_to=date_to, vendor_id=vendor_id)}


@router.get("/dashboard/monthly-trends", response_model=SuccessResponse[list[MonthlyTrend]])
@router.get("/reports/monthly-trends", response_model=SuccessResponse[list[MonthlyTrend]])
def monthly_trends(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    date_from: datetime.date | None = Query(default=None),
    date_to: datetime.date | None = Query(default=None),
    vendor_id: int | None = Query(default=None),
):
    return {"data": get_monthly_trends_service(db, date_from=date_from, date_to=date_to, vendor_id=vendor_id)}


@router.get("/dashboard/discrepancy-distribution", response_model=SuccessResponse[list[DiscrepancyDistribution]])
@router.get("/reports/discrepancy-distribution", response_model=SuccessResponse[list[DiscrepancyDistribution]])
def discrepancy_distribution(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    date_from: datetime.date | None = Query(default=None),
    date_to: datetime.date | None = Query(default=None),
    vendor_id: int | None = Query(default=None),
):
    return {
        "data": get_discrepancy_distribution_service(
            db, date_from=date_from, date_to=date_to, vendor_id=vendor_id
        )
    }


@router.get("/dashboard/recent-activity", response_model=SuccessResponse[list[RecentActivity]])
@router.get("/reports/recent-activity", response_model=SuccessResponse[list[RecentActivity]])
def recent_activity(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    limit: int = Query(default=15, ge=1, le=50),
    date_from: datetime.date | None = Query(default=None),
    date_to: datetime.date | None = Query(default=None),
):
    return {"data": get_recent_activity_service(db, limit=limit, date_from=date_from, date_to=date_to)}


@router.get("/reports/vendor-discrepancy-rates", response_model=SuccessResponse[list[VendorDiscrepancyRate]])
def vendor_discrepancy_rates(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    date_from: datetime.date | None = Query(default=None),
    date_to: datetime.date | None = Query(default=None),
):
    return {"data": get_vendor_discrepancy_rates_service(db, date_from=date_from, date_to=date_to)}


@router.get("/reports/pending-approvals-aging", response_model=SuccessResponse[list[PendingApprovalAging]])
def pending_approvals_aging(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    date_from: datetime.date | None = Query(default=None),
    date_to: datetime.date | None = Query(default=None),
    vendor_id: int | None = Query(default=None),
):
    return {
        "data": get_pending_approvals_aging_service(
            db, date_from=date_from, date_to=date_to, vendor_id=vendor_id
        )
    }


@router.get("/reports/duplicates", response_model=SuccessResponse[list[DuplicateReport]])
def duplicate_report(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    vendor_id: int | None = Query(default=None),
    date_from: datetime.date | None = Query(default=None),
    date_to: datetime.date | None = Query(default=None),
):
    return {"data": get_duplicate_report_service(db, vendor_id=vendor_id, date_from=date_from, date_to=date_to)}
