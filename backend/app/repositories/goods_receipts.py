"""Goods receipt repository."""
from __future__ import annotations

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, joinedload

from app.models.models import GoodsReceipt, GoodsReceiptItem, PurchaseOrder, PurchaseOrderItem


def get_grn_by_id(db: Session, grn_id: int) -> GoodsReceipt | None:
    stmt = (
        select(GoodsReceipt)
        .options(joinedload(GoodsReceipt.items).joinedload(GoodsReceiptItem.po_item))
        .where(GoodsReceipt.id == grn_id)
    )
    return db.scalar(stmt)


def get_grn_by_number(db: Session, grn_number: str) -> GoodsReceipt | None:
    return db.scalar(select(GoodsReceipt).where(GoodsReceipt.grn_number == grn_number))


def list_grns(
    db: Session,
    *,
    po_id: int | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[GoodsReceipt], int]:
    stmt = select(GoodsReceipt)
    count_stmt = select(func.count(GoodsReceipt.id))

    if po_id is not None:
        stmt = stmt.where(GoodsReceipt.po_id == po_id)
        count_stmt = count_stmt.where(GoodsReceipt.po_id == po_id)

    total = db.scalar(count_stmt) or 0
    stmt = (
        stmt.order_by(GoodsReceipt.receipt_date.desc(), GoodsReceipt.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return list(db.scalars(stmt).all()), int(total)


def list_grns_for_po(db: Session, po_id: int) -> list[GoodsReceipt]:
    stmt = (
        select(GoodsReceipt)
        .options(joinedload(GoodsReceipt.items).joinedload(GoodsReceiptItem.po_item))
        .where(GoodsReceipt.po_id == po_id)
        .order_by(GoodsReceipt.receipt_date.asc(), GoodsReceipt.id.asc())
    )
    return list(db.scalars(stmt).unique().all())


def next_grn_number(db: Session) -> str:
    seq_val = db.execute(text("SELECT COALESCE(MAX(id), 0) + 1 FROM goods_receipts")).scalar_one()
    return f"GRN-{seq_val:05d}"
