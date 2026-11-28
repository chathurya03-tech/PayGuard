"""Concurrency tests using real parallel DB connections and threads."""
from __future__ import annotations

import datetime
from concurrent.futures import ThreadPoolExecutor

from app.db import get_session_factory
from app.schemas.goods_receipts import GRNCreate, GRNItemCreate
from app.schemas.invoices import ApproveRequest, InvoiceCreate, InvoiceItemCreate
from app.schemas.purchase_orders import POCreate, POItemCreate
from app.schemas.vendors import VendorCreate
from app.services.grn_service import create_grn_service
from app.services.invoice_service import approve_invoice_service, create_invoice_service
from app.services.po_service import create_po_service
from app.services.vendor_service import create_vendor_service


def test_concurrent_approve_only_one_succeeds(db_session, approver_user):
    v = create_vendor_service(db_session, VendorCreate(name="Conc Vendor"), actor_user_id=approver_user.id)
    po = create_po_service(
        db_session,
        POCreate(
            vendor_id=v.id,
            order_date=datetime.date(2026, 1, 1),
            items=[POItemCreate(line_no=1, description="Item", ordered_quantity="10", unit_price="100.00")],
        ),
        actor_user_id=approver_user.id,
    )
    create_grn_service(
        db_session,
        GRNCreate(
            po_id=po["id"],
            receipt_date=datetime.date(2026, 1, 2),
            items=[GRNItemCreate(po_item_id=po["items"][0]["id"], received_quantity="10")],
        ),
        actor_user_id=approver_user.id,
    )
    inv = create_invoice_service(
        db_session,
        InvoiceCreate(
            invoice_number="INV-CONC-1",
            vendor_id=v.id,
            po_id=po["id"],
            invoice_date=datetime.date(2026, 1, 3),
            subtotal="1000.00",
            tax_amount="0.00",
            total_amount="1000.00",
            items=[
                InvoiceItemCreate(
                    line_no=1,
                    po_item_id=po["items"][0]["id"],
                    description="Item",
                    quantity="10",
                    unit_price="100.00",
                    line_total="1000.00",
                )
            ],
        ),
        actor_user_id=approver_user.id,
    )
    inv_id = inv["invoice"]["id"]
    factory = get_session_factory()

    def _approve():
        with factory() as s:
            try:
                approve_invoice_service(s, inv_id, ApproveRequest(), actor_user_id=approver_user.id)
                return "ok"
            except Exception as exc:
                return type(exc).__name__

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: _approve(), range(2)))

    assert results.count("ok") == 1
    assert len(results) == 2
