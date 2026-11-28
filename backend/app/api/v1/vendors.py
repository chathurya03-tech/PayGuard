"""Vendor API routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import CurrentUser
from app.schemas.common import ListResponse, SuccessResponse
from app.schemas.invoices import InvoiceResponse
from app.schemas.vendors import VendorCreate, VendorResponse, VendorStats, VendorUpdate
from app.services.invoice_service import list_invoices_service
from app.services.vendor_service import (
    create_vendor_service,
    get_vendor_service,
    get_vendor_stats_service,
    list_vendors_service,
    update_vendor_service,
)

router = APIRouter(prefix="/vendors", tags=["vendors"])


@router.get("", response_model=ListResponse[VendorResponse])
def list_vendors(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    search: str | None = Query(default=None),
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    items, total = list_vendors_service(db, search=search, status=status, page=page, page_size=page_size)
    return {"data": items, "meta": {"page": page, "page_size": page_size, "total": total}}


@router.post("", response_model=SuccessResponse[VendorResponse], status_code=201)
def create_vendor(
    payload: VendorCreate,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    vendor = create_vendor_service(db, payload, actor_user_id=current_user["id"])
    return {"data": vendor}


@router.get("/{vendor_id}", response_model=SuccessResponse[VendorResponse])
def get_vendor(
    vendor_id: int,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    return {"data": get_vendor_service(db, vendor_id)}


@router.patch("/{vendor_id}", response_model=SuccessResponse[VendorResponse])
def update_vendor(
    vendor_id: int,
    payload: VendorUpdate,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    return {"data": update_vendor_service(db, vendor_id, payload, actor_user_id=current_user["id"])}


@router.get("/{vendor_id}/stats", response_model=SuccessResponse[VendorStats])
def get_vendor_stats(
    vendor_id: int,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    return {"data": get_vendor_stats_service(db, vendor_id)}


@router.get("/{vendor_id}/invoices", response_model=ListResponse[InvoiceResponse])
def get_vendor_invoices(
    vendor_id: int,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    get_vendor_service(db, vendor_id)
    items, total = list_invoices_service(db, vendor_id=vendor_id, page=page, page_size=page_size)
    return {"data": items, "meta": {"page": page, "page_size": page_size, "total": total}}
