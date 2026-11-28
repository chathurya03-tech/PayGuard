"""Goods receipt (GRN) business service."""
from __future__ import annotations

import datetime
from decimal import Decimal

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import AppError, DuplicateResourceError, InvalidTransitionError, NotFoundError, OverReceiptError
from app.models.models import GoodsReceipt, GoodsReceiptItem
from app.reconciliation.engine import reconcile_po_invoices
from app.repositories.audit import append_audit_log
from app.repositories.goods_receipts import (
    get_grn_by_id,
    get_grn_by_number,
    list_grns,
    next_grn_number,
)
from app.repositories.locks import lock_po
from app.repositories.purchase_orders import get_po_item_progress
from app.schemas.goods_receipts import GRNCreate


def list_grns_service(
    db: Session, *, po_id: int | None = None, page: int = 1, page_size: int = 25
) -> tuple[list[GoodsReceipt], int]:
    return list_grns(db, po_id=po_id, page=page, page_size=page_size)


def create_grn_service(db: Session, payload: GRNCreate, *, actor_user_id: int) -> dict:
    # Global lock order: lock PO row first
    po = lock_po(db, payload.po_id)
    if po.status == "CANCELLED":
        raise InvalidTransitionError("Cannot record goods receipt against a CANCELLED PO")

    if payload.receipt_date < po.order_date or payload.receipt_date > datetime.date.today():
        raise AppError(
            "INVALID_DATE",
            "receipt_date must be between PO order_date and today",
            422,
        )

    grn_number = payload.grn_number.strip() if payload.grn_number else next_grn_number(db)
    if get_grn_by_number(db, grn_number) is not None:
        raise DuplicateResourceError(f"GRN number '{grn_number}' already exists")

    po_items_by_id = {item.id: item for item in po.items}
    progress = get_po_item_progress(db, po.id)

    grn = GoodsReceipt(
        grn_number=grn_number,
        po_id=po.id,
        receipt_date=payload.receipt_date,
        received_by_user_id=actor_user_id,
        notes=payload.notes,
    )
    db.add(grn)
    db.flush()

    seen_po_items = set()
    offending_lines = []
    for item_in in payload.items:
        if item_in.po_item_id in seen_po_items:
            db.rollback()
            raise AppError("DUPLICATE_PO_ITEM", f"Duplicate po_item_id {item_in.po_item_id} in GRN", 422)
        seen_po_items.add(item_in.po_item_id)

        po_item = po_items_by_id.get(item_in.po_item_id)
        if po_item is None:
            db.rollback()
            raise AppError("INVALID_PO_ITEM", f"PO item {item_in.po_item_id} does not belong to PO {po.id}", 422)

        qty = Decimal(item_in.received_quantity)
        if qty <= 0:
            db.rollback()
            raise AppError("INVALID_QUANTITY", "received_quantity must be > 0", 422)

        already_received = Decimal(progress.get(po_item.id, {}).get("received_qty", "0"))
        if already_received + qty > po_item.ordered_quantity:
            offending_lines.append(
                {
                    "po_item_id": po_item.id,
                    "description": po_item.description,
                    "ordered": str(po_item.ordered_quantity),
                    "already_received": str(already_received),
                    "attempted": str(qty),
                }
            )
        else:
            db.add(
                GoodsReceiptItem(
                    grn_id=grn.id,
                    po_id=po.id,
                    po_item_id=po_item.id,
                    received_quantity=qty,
                )
            )

    if offending_lines:
        db.rollback()
        raise OverReceiptError("Over-receipt is not allowed", details={"lines": offending_lines})

    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        msg = str(exc.orig) if getattr(exc, "orig", None) else str(exc)
        if "Over-receipt" in msg:
            raise OverReceiptError(msg) from exc
        raise DuplicateResourceError("Failed to create goods receipt") from exc

    updated_progress = get_po_item_progress(db, po.id)
    all_fully_received = all(
        Decimal(updated_progress.get(i.id, {}).get("received_qty", "0")) >= i.ordered_quantity
        for i in po.items
    )
    any_received = any(
        Decimal(updated_progress.get(i.id, {}).get("received_qty", "0")) > 0
        for i in po.items
    )
    prev_po_status = po.status
    if all_fully_received:
        po.status = "FULLY_RECEIVED"
    elif any_received:
        po.status = "PARTIALLY_RECEIVED"

    append_audit_log(
        db,
        entity_type="goods_receipt",
        entity_id=grn.id,
        action="GRN_RECORDED",
        actor_user_id=actor_user_id,
        after={"grn_number": grn.grn_number, "po_id": po.id, "po_status": po.status},
        metadata={"prev_po_status": prev_po_status},
    )

    reconcile_po_invoices(db, po.id, trigger_reason="GRN_RECORDED", triggered_by_user_id=actor_user_id)
    db.commit()
    return get_grn_detail_service(db, grn.id)


def get_grn_detail_service(db: Session, grn_id: int) -> dict:
    grn = get_grn_by_id(db, grn_id)
    if grn is None:
        raise NotFoundError(f"Goods Receipt {grn_id} not found")
    return {
        "id": grn.id,
        "grn_number": grn.grn_number,
        "po_id": grn.po_id,
        "receipt_date": grn.receipt_date,
        "received_by_user_id": grn.received_by_user_id,
        "notes": grn.notes,
        "created_at": grn.created_at,
        "items": [
            {
                "id": item.id,
                "grn_id": item.grn_id,
                "po_item_id": item.po_item_id,
                "po_id": item.po_id,
                "received_quantity": str(item.received_quantity),
                "product_description": item.po_item.description if item.po_item else None,
            }
            for item in grn.items
        ],
    }
