"""Goods Receipt (GRN) API routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import CurrentUser
from app.schemas.common import ListResponse, SuccessResponse
from app.schemas.goods_receipts import GRNCreate, GRNDetailResponse, GRNResponse
from app.services.grn_service import (
    create_grn_service,
    get_grn_detail_service,
    list_grns_service,
)

router = APIRouter(prefix="/goods-receipts", tags=["goods-receipts"])


@router.get("", response_model=ListResponse[GRNResponse])
def list_goods_receipts(
    current_user: CurrentUser,
    db: Session = Depends(get_db),
    po_id: int | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
):
    items, total = list_grns_service(db, po_id=po_id, page=page, page_size=page_size)
    return {"data": items, "meta": {"page": page, "page_size": page_size, "total": total}}


@router.post("", response_model=SuccessResponse[GRNDetailResponse], status_code=201)
def create_goods_receipt(
    payload: GRNCreate,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    return {"data": create_grn_service(db, payload, actor_user_id=current_user["id"])}


@router.get("/{grn_id}", response_model=SuccessResponse[GRNDetailResponse])
def get_goods_receipt(
    grn_id: int,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    return {"data": get_grn_detail_service(db, grn_id)}
