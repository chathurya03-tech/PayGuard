"""Purchase order business service."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import AppError, DuplicateResourceError, InvalidTransitionError, NotFoundError
from app.models.models import GoodsReceipt, Invoice, PurchaseOrder, PurchaseOrderItem
from app.repositories.audit import append_audit_log
from app.repositories.locks import lock_po
from app.repositories.purchase_orders import (
    get_po_by_id,
    get_po_by_number,
    get_po_item_progress,
    list_pos,
    next_po_number,
)
from app.repositories.vendors import get_vendor_by_id
from app.schemas.purchase_orders import POCreate, POUpdate


def _q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def list_pos_service(
    db: Session,
    *,
    vendor_id: int | None = None,
    status: str | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict], int]:
    rows, total = list_pos(db, vendor_id=vendor_id, status=status, search=search, page=page, page_size=page_size)
    result = []
    for po, vendor_name in rows:
        result.append(
            {
                "id": po.id,
                "po_number": po.po_number,
                "vendor_id": po.vendor_id,
                "vendor_name": vendor_name,
                "order_date": po.order_date,
                "expected_delivery_date": po.expected_delivery_date,
                "status": po.status,
                "total_amount": str(po.total_amount),
                "notes": po.notes,
                "created_at": po.created_at,
            }
        )
    return result, total


def create_po_service(db: Session, payload: POCreate, *, actor_user_id: int) -> dict:
    vendor = get_vendor_by_id(db, payload.vendor_id)
    if vendor is None:
        raise NotFoundError(f"Vendor {payload.vendor_id} not found")
    if vendor.status != "ACTIVE":
        raise AppError("VENDOR_INACTIVE", "Cannot create PO for an INACTIVE vendor", 422)

    if payload.expected_delivery_date and payload.expected_delivery_date < payload.order_date:
        raise AppError("INVALID_DATE", "expected_delivery_date cannot be before order_date", 422)

    po_number = payload.po_number.strip() if payload.po_number else next_po_number(db)
    if get_po_by_number(db, po_number) is not None:
        raise DuplicateResourceError(f"PO number '{po_number}' already exists")

    total_amount = Decimal("0.00")
    po = PurchaseOrder(
        po_number=po_number,
        vendor_id=payload.vendor_id,
        order_date=payload.order_date,
        expected_delivery_date=payload.expected_delivery_date,
        status="OPEN",
        total_amount=total_amount,
        notes=payload.notes,
        created_by=actor_user_id,
    )
    db.add(po)
    db.flush()

    seen_lines = set()
    for item_in in payload.items:
        if item_in.line_no in seen_lines:
            db.rollback()
            raise AppError("DUPLICATE_LINE_NO", f"Duplicate line_no {item_in.line_no}", 422)
        seen_lines.add(item_in.line_no)
        qty = Decimal(item_in.ordered_quantity)
        price = Decimal(item_in.unit_price)
        if qty <= 0 or price < 0:
            db.rollback()
            raise AppError("INVALID_ITEM_AMOUNT", "ordered_quantity must be > 0 and unit_price >= 0", 422)
        total_amount += _q2(qty * price)
        db.add(
            PurchaseOrderItem(
                po_id=po.id,
                line_no=item_in.line_no,
                product_code=item_in.product_code,
                description=item_in.description,
                unit_of_measure=item_in.unit_of_measure,
                ordered_quantity=qty,
                unit_price=price,
            )
        )

    po.total_amount = _q2(total_amount)
    try:
        db.flush()
        append_audit_log(
            db,
            entity_type="purchase_order",
            entity_id=po.id,
            action="PO_CREATED",
            actor_user_id=actor_user_id,
            after={"po_number": po.po_number, "vendor_id": po.vendor_id, "total_amount": str(po.total_amount)},
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateResourceError("Failed to create purchase order due to constraint violation") from exc

    return get_po_detail_service(db, po.id)


def get_po_detail_service(db: Session, po_id: int) -> dict:
    po = get_po_by_id(db, po_id)
    if po is None:
        raise NotFoundError(f"Purchase Order {po_id} not found")

    progress = get_po_item_progress(db, po_id)
    items_out = []
    for item in sorted(po.items, key=lambda x: x.line_no):
        prog = progress.get(item.id, {"received_qty": "0.000", "invoiced_qty": "0.000"})
        rec_qty = Decimal(prog["received_qty"])
        inv_qty = Decimal(prog["invoiced_qty"])
        outstanding = max(Decimal("0.000"), item.ordered_quantity - inv_qty)
        line_total = item.line_total if item.line_total is not None else _q2(item.ordered_quantity * item.unit_price)
        items_out.append(
            {
                "id": item.id,
                "line_no": item.line_no,
                "product_code": item.product_code,
                "description": item.description,
                "unit_of_measure": item.unit_of_measure,
                "ordered_quantity": str(item.ordered_quantity),
                "unit_price": str(item.unit_price),
                "line_total": str(line_total),
                "received_qty": str(rec_qty),
                "invoiced_qty": str(inv_qty),
                "outstanding_qty": str(outstanding),
            }
        )

    return {
        "id": po.id,
        "po_number": po.po_number,
        "vendor_id": po.vendor_id,
        "vendor_name": po.vendor.name if po.vendor else None,
        "order_date": po.order_date,
        "expected_delivery_date": po.expected_delivery_date,
        "status": po.status,
        "total_amount": str(po.total_amount),
        "notes": po.notes,
        "created_at": po.created_at,
        "items": items_out,
    }


def update_po_service(db: Session, po_id: int, payload: POUpdate, *, actor_user_id: int) -> dict:
    po = lock_po(db, po_id)
    if po.status == "CANCELLED":
        raise InvalidTransitionError("Cannot update a CANCELLED purchase order")

    data = payload.model_dump(exclude_unset=True)
    for field, val in data.items():
        setattr(po, field, val)
    db.flush()
    append_audit_log(
        db,
        entity_type="purchase_order",
        entity_id=po.id,
        action="PO_UPDATED",
        actor_user_id=actor_user_id,
        after=data,
    )
    db.commit()
    return get_po_detail_service(db, po_id)


def cancel_po_service(db: Session, po_id: int, *, actor_user_id: int) -> dict:
    po = lock_po(db, po_id)
    if po.status == "CANCELLED":
        raise InvalidTransitionError("Purchase order is already CANCELLED")

    grn_count = db.scalar(select(func.count(GoodsReceipt.id)).where(GoodsReceipt.po_id == po_id)) or 0
    if grn_count > 0:
        raise InvalidTransitionError("Cannot cancel PO: goods receipts already exist for this PO")

    live_inv_count = (
        db.scalar(
            select(func.count(Invoice.id)).where(
                Invoice.po_id == po_id,
                Invoice.status != "REJECTED",
            )
        )
        or 0
    )
    if live_inv_count > 0:
        raise InvalidTransitionError("Cannot cancel PO: non-rejected invoices exist for this PO")

    before = {"status": po.status}
    po.status = "CANCELLED"
    db.flush()
    append_audit_log(
        db,
        entity_type="purchase_order",
        entity_id=po.id,
        action="PO_CANCELLED",
        actor_user_id=actor_user_id,
        before=before,
        after={"status": "CANCELLED"},
    )
    db.commit()
    return get_po_detail_service(db, po_id)
