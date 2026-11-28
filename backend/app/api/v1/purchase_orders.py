"""Purchase Order API routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import CurrentUser
from app.schemas.common import ListResponse, SuccessResponse
from app.schemas.goods_receipts import GRNResponse
from app.schemas.invoices import InvoiceResponse
from app.schemas.purchase_orders import POCreate, PODetailResponse, POResponse, POUpdate
from app.services.grn_service import list_grns_service
from app.services.invoice_service import list_invoices_service
from app.services.po_service import (
    cancel_po_service,
    create_po_service,
    get_po_detail_service,
    list_pos_service,
    update_po_service,
)

router = APIRouter(prefix="/purchase-orders", tags=["purchase-orders"])


@router.get("", response_model=ListResponse[POResponse])
def list_purchase_orders(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    vendor_id: int | None = Query(default=None),
    status: str | None = Query(default=None),
    q: str | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    items, total = list_pos_service(
        db, vendor_id=vendor_id, status=status, search=q or search, page=page, page_size=page_size
    )
    return {"data": items, "meta": {"page": page, "page_size": page_size, "total": total}}


@router.post("", response_model=SuccessResponse[PODetailResponse], status_code=201)
def create_purchase_order(
    payload: POCreate,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    return {"data": create_po_service(db, payload, actor_user_id=current_user["id"])}


@router.get("/{po_id}", response_model=SuccessResponse[PODetailResponse])
def get_purchase_order(
    po_id: int,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    return {"data": get_po_detail_service(db, po_id)}


@router.patch("/{po_id}", response_model=SuccessResponse[PODetailResponse])
def update_purchase_order(
    po_id: int,
    payload: POUpdate,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    return {"data": update_po_service(db, po_id, payload, actor_user_id=current_user["id"])}


@router.post("/{po_id}/cancel", response_model=SuccessResponse[PODetailResponse])
def cancel_purchase_order(
    po_id: int,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    return {"data": cancel_po_service(db, po_id, actor_user_id=current_user["id"])}


@router.get("/{po_id}/goods-receipts", response_model=ListResponse[GRNResponse])
def list_po_goods_receipts(
    po_id: int,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    get_po_detail_service(db, po_id)
    items, total = list_grns_service(db, po_id=po_id, page=page, page_size=page_size)
    return {"data": items, "meta": {"page": page, "page_size": page_size, "total": total}}


@router.get("/{po_id}/invoices", response_model=ListResponse[InvoiceResponse])
def list_po_invoices(
    po_id: int,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    get_po_detail_service(db, po_id)
    items, total = list_invoices_service(db, po_id=po_id, page=page, page_size=page_size)
    return {"data": items, "meta": {"page": page, "page_size": page_size, "total": total}}
