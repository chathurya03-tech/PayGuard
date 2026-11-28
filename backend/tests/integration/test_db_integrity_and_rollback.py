"""Integration tests against real PostgreSQL: triggers, composite FKs, and transaction rollback."""
from __future__ import annotations

import datetime
from decimal import Decimal

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.models import AuditLog, GoodsReceipt, GoodsReceiptItem, Invoice, PurchaseOrder, PurchaseOrderItem, Vendor
from app.schemas.invoices import InvoiceCreate, InvoiceItemCreate
from app.services.invoice_service import create_invoice_service


def test_audit_log_is_append_only(db_session: Session):
    entry = AuditLog(entity_type="test", entity_id=1, action="TEST_ACT", actor_type="SYSTEM")
    db_session.add(entry)
    db_session.commit()

    with pytest.raises(Exception, match="append-only"):
        db_session.execute(text("UPDATE audit_logs SET action = 'TAMPERED' WHERE id = :id"), {"id": entry.id})
        db_session.commit()
    db_session.rollback()

    with pytest.raises(Exception, match="append-only"):
        db_session.execute(text("DELETE FROM audit_logs WHERE id = :id"), {"id": entry.id})
        db_session.commit()
    db_session.rollback()


def test_composite_fk_rejects_foreign_po_item(db_session: Session):
    v = Vendor(name="FK Test Vendor", status="ACTIVE")
    db_session.add(v)
    db_session.flush()

    po1 = PurchaseOrder(po_number="PO-FK-1", vendor_id=v.id, order_date=datetime.date(2026, 1, 1), total_amount=Decimal("100"))
    po2 = PurchaseOrder(po_number="PO-FK-2", vendor_id=v.id, order_date=datetime.date(2026, 1, 1), total_amount=Decimal("100"))
    db_session.add_all([po1, po2])
    db_session.flush()

    poi2 = PurchaseOrderItem(po_id=po2.id, line_no=1, description="Foreign item", ordered_quantity=Decimal("10"), unit_price=Decimal("10"))
    db_session.add(poi2)
    db_session.flush()

    grn1 = GoodsReceipt(grn_number="GRN-FK-1", po_id=po1.id, receipt_date=datetime.date(2026, 1, 2))
    db_session.add(grn1)
    db_session.flush()

    db_session.add(GoodsReceiptItem(grn_id=grn1.id, po_id=po1.id, po_item_id=poi2.id, received_quantity=Decimal("1")))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_transaction_rollback_on_invoice_failure(db_session: Session, analyst_user):
    v = Vendor(name="Rollback Vendor", status="ACTIVE")
    db_session.add(v)
    db_session.flush()
    po = PurchaseOrder(po_number="PO-RB-1", vendor_id=v.id, order_date=datetime.date(2026, 1, 1), total_amount=Decimal("100"))
    db_session.add(po)
    db_session.commit()

    before_audits = db_session.scalar(select(func.count(AuditLog.id)))

    # Duplicate line_no forces failure mid-invoice-creation
    bad_payload = InvoiceCreate(
        invoice_number="INV-RB-1",
        vendor_id=v.id,
        po_id=po.id,
        invoice_date=datetime.date(2026, 1, 2),
        subtotal="100.00",
        tax_amount="0.00",
        total_amount="100.00",
        items=[
            InvoiceItemCreate(line_no=1, description="A", quantity="1", unit_price="50.00", line_total="50.00"),
            InvoiceItemCreate(line_no=1, description="B", quantity="1", unit_price="50.00", line_total="50.00"),
        ],
    )
    with pytest.raises(Exception):
        create_invoice_service(db_session, bad_payload, actor_user_id=analyst_user.id)

    after_audits = db_session.scalar(select(func.count(AuditLog.id)))
    inv_count = db_session.scalar(select(func.count(Invoice.id)))
    assert inv_count == 0
    assert after_audits == before_audits
