"""Idempotent realistic seed data for LedgerPilot."""
from __future__ import annotations

import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import (
    Approval,
    GoodsReceipt,
    GoodsReceiptItem,
    InvestigationNote,
    Invoice,
    InvoiceItem,
    PurchaseOrder,
    PurchaseOrderItem,
    User,
    Vendor,
)
from app.reconciliation.engine import run_reconciliation
from app.repositories.audit import append_audit_log
from app.security import hash_password


def seed_database(db: Session) -> dict[str, int]:
    """Populate PostgreSQL with realistic demo data if not already seeded."""
    existing = db.scalar(select(User).where(User.email == "approver@ledgerpilot.dev"))
    if existing is not None:
        return {"status": "already_seeded"}

    # 1. Users
    approver = User(
        email="approver@ledgerpilot.dev",
        password_hash=hash_password("LedgerPilot123!"),
        full_name="Aarav Mehta",
        role="approver",
        is_active=True,
    )
    analyst = User(
        email="analyst@ledgerpilot.dev",
        password_hash=hash_password("LedgerPilot123!"),
        full_name="Priya Nair",
        role="analyst",
        is_active=True,
    )
    db.add_all([approver, analyst])
    db.flush()

    # 2. Vendors
    v_apex = Vendor(
        name="Apex Peripherals Pvt Ltd",
        email="billing@apexperipherals.in",
        phone="+91-80-4123-8800",
        address="Plot 42, Electronic City Phase 1, Bengaluru 560100",
        tax_id="29AABCA1234F1Z5",
        status="ACTIVE",
    )
    v_nova = Vendor(
        name="Nova Cloud Hardware",
        email="accounts@novahardware.in",
        phone="+91-22-6789-2100",
        address="Unit 18, Andheri East, Mumbai 400069",
        tax_id="27AAACN5678K1Z2",
        status="ACTIVE",
    )
    v_veridian = Vendor(
        name="Veridian Office Solutions",
        email="ar@veridianoffice.in",
        phone="+91-11-4090-3300",
        address="Sector 18, Gurugram 122015",
        tax_id="06AAACV9012M1Z8",
        status="ACTIVE",
    )
    v_zenith = Vendor(
        name="Zenith Logistics & Packaging",
        email="invoices@zenithpack.in",
        phone="+91-44-2250-7711",
        address="Guindy Industrial Estate, Chennai 600032",
        tax_id="33AAACZ3456P1Z1",
        status="ACTIVE",
    )
    db.add_all([v_apex, v_nova, v_veridian, v_zenith])
    db.flush()

    today = datetime.date.today()
    d_60 = today - datetime.timedelta(days=60)
    d_35 = today - datetime.timedelta(days=35)
    d_20 = today - datetime.timedelta(days=20)
    d_10 = today - datetime.timedelta(days=10)
    d_5 = today - datetime.timedelta(days=5)
    d_2 = today - datetime.timedelta(days=2)

    # 3. Purchase Orders
    # PO-00101: Flagship demo scenario (100 monitors @ 10,000)
    po_101 = PurchaseOrder(
        po_number="PO-00101",
        vendor_id=v_apex.id,
        order_date=d_20,
        expected_delivery_date=d_10,
        status="PARTIALLY_RECEIVED",
        total_amount=Decimal("1000000.00"),
        notes="Q4 Engineering Workstation Monitors",
        created_by=analyst.id,
    )
    db.add(po_101)
    db.flush()
    poi_101_1 = PurchaseOrderItem(
        po_id=po_101.id,
        line_no=1,
        product_code="MON-27-4K",
        description="27-inch 4K IPS Monitor",
        unit_of_measure="EA",
        ordered_quantity=Decimal("100.000"),
        unit_price=Decimal("10000.0000"),
    )
    db.add(poi_101_1)

    # PO-00102: Nova Cloud Hardware (50 docking stations @ 8,500) - Clean match & approved
    po_102 = PurchaseOrder(
        po_number="PO-00102",
        vendor_id=v_nova.id,
        order_date=d_60,
        expected_delivery_date=d_35,
        status="FULLY_RECEIVED",
        total_amount=Decimal("425000.00"),
        notes="USB-C Thunderbolt Docking Stations",
        created_by=analyst.id,
    )
    db.add(po_102)
    db.flush()
    poi_102_1 = PurchaseOrderItem(
        po_id=po_102.id,
        line_no=1,
        product_code="DOCK-TB4",
        description="Thunderbolt 4 Docking Station",
        unit_of_measure="EA",
        ordered_quantity=Decimal("50.000"),
        unit_price=Decimal("8500.0000"),
    )
    db.add(poi_102_1)

    # PO-00103: Veridian Office Solutions (20 Ergonomic Chairs @ 15,000) - Matched awaiting approval
    po_103 = PurchaseOrder(
        po_number="PO-00103",
        vendor_id=v_veridian.id,
        order_date=d_35,
        expected_delivery_date=d_20,
        status="FULLY_RECEIVED",
        total_amount=Decimal("300000.00"),
        notes="Ergonomic Mesh Chairs for Floor 3",
        created_by=analyst.id,
    )
    db.add(po_103)
    db.flush()
    poi_103_1 = PurchaseOrderItem(
        po_id=po_103.id,
        line_no=1,
        product_code="CHR-ERG-01",
        description="Ergonomic Mesh Task Chair",
        unit_of_measure="EA",
        ordered_quantity=Decimal("20.000"),
        unit_price=Decimal("15000.0000"),
    )
    db.add(poi_103_1)

    # PO-00104: Apex Peripherals (40 Mechanical Keyboards @ 4,500) - For duplicate & extra flagged cases
    po_104 = PurchaseOrder(
        po_number="PO-00104",
        vendor_id=v_apex.id,
        order_date=d_35,
        expected_delivery_date=d_20,
        status="FULLY_RECEIVED",
        total_amount=Decimal("180000.00"),
        notes="Wireless Mechanical Keyboards",
        created_by=analyst.id,
    )
    db.add(po_104)
    db.flush()
    poi_104_1 = PurchaseOrderItem(
        po_id=po_104.id,
        line_no=1,
        product_code="KB-MECH-WL",
        description="Wireless Mechanical Keyboard",
        unit_of_measure="EA",
        ordered_quantity=Decimal("40.000"),
        unit_price=Decimal("4500.0000"),
    )
    db.add(poi_104_1)

    # PO-00105: Zenith Logistics (200 Shipping Cartons @ 250)
    po_105 = PurchaseOrder(
        po_number="PO-00105",
        vendor_id=v_zenith.id,
        order_date=d_10,
        expected_delivery_date=d_5,
        status="FULLY_RECEIVED",
        total_amount=Decimal("50000.00"),
        notes="Heavy-duty Corrugated Cartons",
        created_by=analyst.id,
    )
    db.add(po_105)
    db.flush()
    poi_105_1 = PurchaseOrderItem(
        po_id=po_105.id,
        line_no=1,
        product_code="BOX-HD-200",
        description="Heavy-duty Corrugated Carton",
        unit_of_measure="EA",
        ordered_quantity=Decimal("200.000"),
        unit_price=Decimal("250.0000"),
    )
    db.add(poi_105_1)
    db.flush()

    # 4. Goods Receipts
    # GRN-00101: 95 monitors received against PO-00101 (partial)
    grn_101 = GoodsReceipt(
        grn_number="GRN-00101",
        po_id=po_101.id,
        receipt_date=d_10,
        received_by_user_id=analyst.id,
        notes="5 units short-shipped by carrier; remaining 5 backordered",
    )
    db.add(grn_101)
    db.flush()
    db.add(GoodsReceiptItem(grn_id=grn_101.id, po_id=po_101.id, po_item_id=poi_101_1.id, received_quantity=Decimal("95.000")))

    # GRN-00102a & 102b: Partial receipts totaling 50 for PO-00102
    grn_102a = GoodsReceipt(grn_number="GRN-00102A", po_id=po_102.id, receipt_date=d_35, received_by_user_id=analyst.id, notes="Batch 1")
    grn_102b = GoodsReceipt(grn_number="GRN-00102B", po_id=po_102.id, receipt_date=d_20, received_by_user_id=analyst.id, notes="Batch 2")
    db.add_all([grn_102a, grn_102b])
    db.flush()
    db.add(GoodsReceiptItem(grn_id=grn_102a.id, po_id=po_102.id, po_item_id=poi_102_1.id, received_quantity=Decimal("30.000")))
    db.add(GoodsReceiptItem(grn_id=grn_102b.id, po_id=po_102.id, po_item_id=poi_102_1.id, received_quantity=Decimal("20.000")))

    # GRN-00103: 20 chairs
    grn_103 = GoodsReceipt(grn_number="GRN-00103", po_id=po_103.id, receipt_date=d_20, received_by_user_id=analyst.id)
    db.add(grn_103)
    db.flush()
    db.add(GoodsReceiptItem(grn_id=grn_103.id, po_id=po_103.id, po_item_id=poi_103_1.id, received_quantity=Decimal("20.000")))

    # GRN-00104: 40 keyboards
    grn_104 = GoodsReceipt(grn_number="GRN-00104", po_id=po_104.id, receipt_date=d_20, received_by_user_id=analyst.id)
    db.add(grn_104)
    db.flush()
    db.add(GoodsReceiptItem(grn_id=grn_104.id, po_id=po_104.id, po_item_id=poi_104_1.id, received_quantity=Decimal("40.000")))

    # GRN-00105: 200 cartons
    grn_105 = GoodsReceipt(grn_number="GRN-00105", po_id=po_105.id, receipt_date=d_5, received_by_user_id=analyst.id)
    db.add(grn_105)
    db.flush()
    db.add(GoodsReceiptItem(grn_id=grn_105.id, po_id=po_105.id, po_item_id=poi_105_1.id, received_quantity=Decimal("200.000")))
    db.flush()

    # 5. Invoices
    # INV-101: Clean match & Approved (Nova Cloud Hardware, 50 docks @ 8,500 = 425,000)
    inv_101 = Invoice(
        invoice_number="INV-101",
        vendor_id=v_nova.id,
        po_id=po_102.id,
        invoice_date=d_20,
        due_date=today + datetime.timedelta(days=10),
        subtotal=Decimal("425000.00"),
        tax_amount=Decimal("0.00"),
        total_amount=Decimal("425000.00"),
        status="PENDING",
        created_by=analyst.id,
    )
    db.add(inv_101)
    db.flush()
    db.add(InvoiceItem(invoice_id=inv_101.id, line_no=1, po_item_id=poi_102_1.id, description="Thunderbolt 4 Docking Station", quantity=Decimal("50.000"), unit_price=Decimal("8500.0000"), line_total=Decimal("425000.00")))
    db.flush()
    run_reconciliation(db, inv_101.id, trigger_reason="SEED", triggered_by_user_id=analyst.id)
    inv_101.status = "APPROVED"
    db.add(Approval(invoice_id=inv_101.id, decision="APPROVED", decided_by=approver.id, reason="Verified against both partial GRNs", is_override=False))

    # INV-102: Flagship Demo Scenario (Apex Peripherals, 100 monitors billed @ 10,500 vs 95 received @ 10,000)
    inv_102 = Invoice(
        invoice_number="INV-102",
        vendor_id=v_apex.id,
        po_id=po_101.id,
        invoice_date=d_5,
        due_date=today + datetime.timedelta(days=25),
        subtotal=Decimal("1050000.00"),
        tax_amount=Decimal("0.00"),
        total_amount=Decimal("1050000.00"),
        status="PENDING",
        notes="Vendor billed full 100 units at revised price",
        created_by=analyst.id,
    )
    db.add(inv_102)
    db.flush()
    db.add(InvoiceItem(invoice_id=inv_102.id, line_no=1, po_item_id=poi_101_1.id, description="27-inch 4K IPS Monitor", quantity=Decimal("100.000"), unit_price=Decimal("10500.0000"), line_total=Decimal("1050000.00")))
    db.flush()
    run_reconciliation(db, inv_102.id, trigger_reason="SEED", triggered_by_user_id=analyst.id)
    db.add(InvestigationNote(invoice_id=inv_102.id, author_id=analyst.id, body="Contacted Apex Peripherals regarding 5 short-shipped monitors and ₹500 unit price hike."))

    # INV-103: Matched awaiting approval (Veridian, 20 chairs @ 15,000)
    inv_103 = Invoice(
        invoice_number="INV-103",
        vendor_id=v_veridian.id,
        po_id=po_103.id,
        invoice_date=d_10,
        due_date=today + datetime.timedelta(days=20),
        subtotal=Decimal("300000.00"),
        tax_amount=Decimal("0.00"),
        total_amount=Decimal("300000.00"),
        status="PENDING",
        created_by=analyst.id,
    )
    db.add(inv_103)
    db.flush()
    db.add(InvoiceItem(invoice_id=inv_103.id, line_no=1, po_item_id=poi_103_1.id, description="Ergonomic Mesh Task Chair", quantity=Decimal("20.000"), unit_price=Decimal("15000.0000"), line_total=Decimal("300000.00")))
    db.flush()
    run_reconciliation(db, inv_103.id, trigger_reason="SEED", triggered_by_user_id=analyst.id)

    # INV-104 & INV-104 (duplicate number normalized) + INV-105 (price mismatch) for Apex Peripherals
    inv_104 = Invoice(
        invoice_number="INV-104",
        vendor_id=v_apex.id,
        po_id=po_104.id,
        invoice_date=d_10,
        due_date=today + datetime.timedelta(days=20),
        subtotal=Decimal("90000.00"),
        tax_amount=Decimal("0.00"),
        total_amount=Decimal("90000.00"),
        status="PENDING",
        created_by=analyst.id,
    )
    db.add(inv_104)
    db.flush()
    db.add(InvoiceItem(invoice_id=inv_104.id, line_no=1, po_item_id=poi_104_1.id, description="Wireless Mechanical Keyboard", quantity=Decimal("20.000"), unit_price=Decimal("4500.0000"), line_total=Decimal("90000.00")))
    db.flush()
    run_reconciliation(db, inv_104.id, trigger_reason="SEED", triggered_by_user_id=analyst.id)

    # Duplicate invoice number with extra hyphen/spaces (normalizes to INV104)
    inv_104_dup = Invoice(
        invoice_number="INV 104",
        vendor_id=v_apex.id,
        po_id=po_104.id,
        invoice_date=d_5,
        due_date=today + datetime.timedelta(days=25),
        subtotal=Decimal("90000.00"),
        tax_amount=Decimal("0.00"),
        total_amount=Decimal("90000.00"),
        status="PENDING",
        notes="Re-submitted copy of INV-104",
        created_by=analyst.id,
    )
    db.add(inv_104_dup)
    db.flush()
    db.add(InvoiceItem(invoice_id=inv_104_dup.id, line_no=1, po_item_id=poi_104_1.id, description="Wireless Mechanical Keyboard", quantity=Decimal("20.000"), unit_price=Decimal("4500.0000"), line_total=Decimal("90000.00")))
    db.flush()
    run_reconciliation(db, inv_104_dup.id, trigger_reason="SEED", triggered_by_user_id=analyst.id)

    # INV-105: Zenith Logistics clean first invoice, then INV-106 possible content duplicate within 7 days
    inv_105 = Invoice(
        invoice_number="INV-105",
        vendor_id=v_zenith.id,
        po_id=po_105.id,
        invoice_date=d_5,
        due_date=today + datetime.timedelta(days=25),
        subtotal=Decimal("25000.00"),
        tax_amount=Decimal("0.00"),
        total_amount=Decimal("25000.00"),
        status="PENDING",
        created_by=analyst.id,
    )
    db.add(inv_105)
    db.flush()
    db.add(InvoiceItem(invoice_id=inv_105.id, line_no=1, po_item_id=poi_105_1.id, description="Heavy-duty Corrugated Carton", quantity=Decimal("100.000"), unit_price=Decimal("250.0000"), line_total=Decimal("25000.00")))
    db.flush()
    run_reconciliation(db, inv_105.id, trigger_reason="SEED", triggered_by_user_id=analyst.id)

    inv_106 = Invoice(
        invoice_number="INV-106",
        vendor_id=v_zenith.id,
        po_id=po_105.id,
        invoice_date=d_2,
        due_date=today + datetime.timedelta(days=28),
        subtotal=Decimal("25000.00"),
        tax_amount=Decimal("0.00"),
        total_amount=Decimal("25000.00"),
        status="PENDING",
        created_by=analyst.id,
    )
    db.add(inv_106)
    db.flush()
    db.add(InvoiceItem(invoice_id=inv_106.id, line_no=1, po_item_id=poi_105_1.id, description="Heavy-duty Corrugated Carton", quantity=Decimal("100.000"), unit_price=Decimal("250.0000"), line_total=Decimal("25000.00")))
    db.flush()
    run_reconciliation(db, inv_106.id, trigger_reason="SEED", triggered_by_user_id=analyst.id)

    append_audit_log(
        db,
        entity_type="system",
        entity_id=1,
        action="DATABASE_SEEDED",
        actor_type="SYSTEM",
        after={"vendors": 4, "pos": 5, "grns": 6, "invoices": 7},
    )
    db.commit()
    return {"status": "seeded", "vendors": 4, "pos": 5, "grns": 6, "invoices": 7}
