"""SQLAlchemy ORM models for LedgerPilot."""
from __future__ import annotations

import datetime
import uuid
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Computed,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, server_default=text("nextval('users_id_seq')"))
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"), nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=text("now()"), nullable=False
    )
    updated_at: Mapped[datetime.datetime | None] = mapped_column(TIMESTAMP(timezone=True))

    __table_args__ = (
        CheckConstraint("email = lower(email)", name="ck_users_email_lowercase"),
        CheckConstraint("role IN ('approver', 'analyst')", name="ck_users_role"),
    )


class Vendor(Base):
    __tablename__ = "vendors"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, server_default=text("nextval('vendors_id_seq')"))
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(50))
    address: Mapped[str | None] = mapped_column(Text)
    tax_id: Mapped[str | None] = mapped_column(String(15))
    status: Mapped[str] = mapped_column(String(20), server_default=text("'ACTIVE'"), nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=text("now()"), nullable=False
    )
    updated_at: Mapped[datetime.datetime | None] = mapped_column(TIMESTAMP(timezone=True))

    purchase_orders: Mapped[list["PurchaseOrder"]] = relationship(back_populates="vendor")
    invoices: Mapped[list["Invoice"]] = relationship(back_populates="vendor")

    __table_args__ = (
        CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="ck_vendors_status"),
        CheckConstraint(
            "email IS NULL OR email ~* '^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$'",
            name="ck_vendors_email_format",
        ),
        CheckConstraint(
            "tax_id IS NULL OR tax_id ~ '^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$'",
            name="ck_vendors_gstin",
        ),
    )


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, server_default=text("nextval('purchase_orders_id_seq')"))
    po_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    vendor_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("vendors.id", ondelete="RESTRICT"), nullable=False)
    order_date: Mapped[datetime.date] = mapped_column(Date, nullable=False)
    expected_delivery_date: Mapped[datetime.date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(30), server_default=text("'OPEN'"), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), server_default=text("0"), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=text("now()"), nullable=False
    )
    updated_at: Mapped[datetime.datetime | None] = mapped_column(TIMESTAMP(timezone=True))

    vendor: Mapped["Vendor"] = relationship(back_populates="purchase_orders")
    items: Mapped[list["PurchaseOrderItem"]] = relationship(back_populates="purchase_order", cascade="all, delete-orphan")
    goods_receipts: Mapped[list["GoodsReceipt"]] = relationship(back_populates="purchase_order")
    invoices: Mapped[list["Invoice"]] = relationship(back_populates="purchase_order")

    __table_args__ = (
        CheckConstraint("status IN ('OPEN', 'PARTIALLY_RECEIVED', 'FULLY_RECEIVED', 'CANCELLED')", name="ck_po_status"),
        CheckConstraint("total_amount >= 0", name="ck_po_total_amount"),
        CheckConstraint(
            "expected_delivery_date IS NULL OR expected_delivery_date >= order_date",
            name="ck_po_delivery_after_order",
        ),
    )


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, server_default=text("nextval('purchase_order_items_id_seq')"))
    po_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False)
    line_no: Mapped[int] = mapped_column(Integer, nullable=False)
    product_code: Mapped[str | None] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text, nullable=False)
    unit_of_measure: Mapped[str] = mapped_column(String(20), server_default=text("'EA'"), nullable=False)
    ordered_quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    # line_total is a generated column, defined in migration
    line_total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=True)

    purchase_order: Mapped["PurchaseOrder"] = relationship(back_populates="items")
    goods_receipt_items: Mapped[list["GoodsReceiptItem"]] = relationship(back_populates="po_item")
    invoice_items: Mapped[list["InvoiceItem"]] = relationship(back_populates="po_item")

    __table_args__ = (
        UniqueConstraint("po_id", "line_no", name="uq_poi_po_line"),
        UniqueConstraint("id", "po_id", name="uq_poi_id_po"),
        CheckConstraint("ordered_quantity > 0", name="ck_poi_qty_positive"),
        CheckConstraint("unit_price >= 0", name="ck_poi_price_nonneg"),
    )


class GoodsReceipt(Base):
    __tablename__ = "goods_receipts"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, server_default=text("nextval('goods_receipts_id_seq')"))
    grn_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    po_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("purchase_orders.id", ondelete="RESTRICT"), nullable=False)
    receipt_date: Mapped[datetime.date] = mapped_column(Date, nullable=False)
    received_by_user_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="RESTRICT"))
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=text("now()"), nullable=False
    )

    purchase_order: Mapped["PurchaseOrder"] = relationship(back_populates="goods_receipts")
    items: Mapped[list["GoodsReceiptItem"]] = relationship(back_populates="goods_receipt", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("id", "po_id", name="uq_grn_id_po"),
    )



class GoodsReceiptItem(Base):
    __tablename__ = "goods_receipt_items"

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        server_default=text("nextval('goods_receipt_items_id_seq')")
    )
    grn_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    po_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    po_item_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    received_quantity: Mapped[Decimal] = mapped_column(
        Numeric(14, 3), nullable=False
    )

    goods_receipt: Mapped["GoodsReceipt"] = relationship(
        back_populates="items"
    )
    po_item: Mapped["PurchaseOrderItem"] = relationship(
        back_populates="goods_receipt_items"
    )

    __table_args__ = (
        UniqueConstraint(
            "grn_id", "po_item_id",
            name="uq_gri_grn_poi"
        ),
        CheckConstraint(
            "received_quantity > 0",
            name="ck_gri_qty_positive"
        ),
        ForeignKeyConstraint(
            ["grn_id", "po_id"],
            ["goods_receipts.id", "goods_receipts.po_id"],
            name="fk_gri_grn_po"
        ),
        ForeignKeyConstraint(
            ["po_item_id", "po_id"],
            ["purchase_order_items.id", "purchase_order_items.po_id"],
            name="fk_gri_poi_po"
        ),
    )



class Invoice(Base):
    __tablename__ = "invoices"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, server_default=text("nextval('invoices_id_seq')"))
    invoice_number: Mapped[str] = mapped_column(String(100), nullable=False)
    # invoice_number_normalized is a generated column, defined in migration
    invoice_number_normalized: Mapped[str | None] = mapped_column(String(100))
    vendor_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("vendors.id", ondelete="RESTRICT"), nullable=False)
    po_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("purchase_orders.id", ondelete="RESTRICT"), nullable=False)
    invoice_date: Mapped[datetime.date] = mapped_column(Date, nullable=False)
    due_date: Mapped[datetime.date | None] = mapped_column(Date)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    tax_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(20), server_default=text("'PENDING'"), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=text("now()"), nullable=False
    )
    updated_at: Mapped[datetime.datetime | None] = mapped_column(TIMESTAMP(timezone=True))

    vendor: Mapped["Vendor"] = relationship(back_populates="invoices")
    purchase_order: Mapped["PurchaseOrder"] = relationship(back_populates="invoices")
    items: Mapped[list["InvoiceItem"]] = relationship(back_populates="invoice", cascade="all, delete-orphan")
    reconciliation_runs: Mapped[list["ReconciliationRun"]] = relationship(back_populates="invoice")
    discrepancies: Mapped[list["Discrepancy"]] = relationship(back_populates="invoice")
    approval: Mapped["Approval | None"] = relationship(back_populates="invoice", uselist=False)
    notes_entries: Mapped[list["InvestigationNote"]] = relationship(back_populates="invoice")

    __table_args__ = (
        UniqueConstraint("vendor_id", "invoice_number", name="uq_invoice_vendor_number"),
        CheckConstraint("status IN ('PENDING', 'MATCHED', 'FLAGGED', 'APPROVED', 'REJECTED')", name="ck_inv_status"),
        CheckConstraint("subtotal >= 0", name="ck_inv_subtotal"),
        CheckConstraint("tax_amount >= 0", name="ck_inv_tax"),
        CheckConstraint("total_amount >= 0", name="ck_inv_total"),
        CheckConstraint("due_date IS NULL OR due_date >= invoice_date", name="ck_inv_due_after_invoice"),
    )


class InvoiceItem(Base):
    __tablename__ = "invoice_items"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, server_default=text("nextval('invoice_items_id_seq')"))
    invoice_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False)
    line_no: Mapped[int] = mapped_column(Integer, nullable=False)
    po_item_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("purchase_order_items.id", ondelete="RESTRICT"))
    description: Mapped[str] = mapped_column(Text, nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    invoice: Mapped["Invoice"] = relationship(back_populates="items")
    po_item: Mapped["PurchaseOrderItem | None"] = relationship(back_populates="invoice_items")

    __table_args__ = (
        UniqueConstraint("invoice_id", "line_no", name="uq_ii_invoice_line"),
        CheckConstraint("quantity > 0", name="ck_ii_qty_positive"),
        CheckConstraint("unit_price >= 0", name="ck_ii_price_nonneg"),
        CheckConstraint("line_total >= 0", name="ck_ii_total_nonneg"),
        # Partial unique index defined in migration
    )


class ReconciliationSettings(Base):
    __tablename__ = "reconciliation_settings"

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    price_tolerance_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), server_default=text("1.000"), nullable=False)
    price_tolerance_abs: Mapped[Decimal] = mapped_column(Numeric(14, 4), server_default=text("0"), nullable=False)
    qty_tolerance_units: Mapped[Decimal] = mapped_column(Numeric(14, 3), server_default=text("0"), nullable=False)
    amount_tolerance: Mapped[Decimal] = mapped_column(Numeric(14, 2), server_default=text("0.01"), nullable=False)
    duplicate_window_days: Mapped[int] = mapped_column(Integer, server_default=text("7"), nullable=False)
    updated_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="RESTRICT"))
    updated_at: Mapped[datetime.datetime | None] = mapped_column(TIMESTAMP(timezone=True))

    __table_args__ = (
        CheckConstraint("id = 1", name="ck_recsettings_singleton"),
        CheckConstraint("duplicate_window_days >= 0", name="ck_recsettings_dupwindow"),
    )


class ReconciliationRun(Base):
    __tablename__ = "reconciliation_runs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, server_default=text("nextval('reconciliation_runs_id_seq')"))
    invoice_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("invoices.id", ondelete="RESTRICT"), nullable=False)
    run_number: Mapped[int] = mapped_column(Integer, nullable=False)
    trigger_reason: Mapped[str] = mapped_column(String(50), nullable=False)
    triggered_by_user_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="RESTRICT"))
    result_status: Mapped[str] = mapped_column(String(20), nullable=False)
    critical_count: Mapped[int] = mapped_column(Integer, server_default=text("0"), nullable=False)
    warning_count: Mapped[int] = mapped_column(Integer, server_default=text("0"), nullable=False)
    total_discrepancy_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), server_default=text("0"), nullable=False)
    settings_snapshot: Mapped[dict | None] = mapped_column(JSONB)
    facts_hash: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=text("now()"), nullable=False
    )

    invoice: Mapped["Invoice"] = relationship(back_populates="reconciliation_runs")
    line_results: Mapped[list["ReconciliationLineResult"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    discrepancies: Mapped[list["Discrepancy"]] = relationship(
        back_populates="run", cascade="all, delete-orphan",
        foreign_keys="[Discrepancy.run_id]",
    )

    __table_args__ = (
        UniqueConstraint("invoice_id", "run_number", name="uq_recrun_invoice_number"),
        CheckConstraint(
            "trigger_reason IN ('INVOICE_CREATED', 'MANUAL', 'GRN_RECORDED', 'PO_CHANGED', 'SIBLING_INVOICE_CHANGED', 'PRE_APPROVAL_CHECK', 'SEED')",
            name="ck_recrun_trigger",
        ),
        CheckConstraint("result_status IN ('MATCHED', 'FLAGGED')", name="ck_recrun_status"),
    )


class ReconciliationLineResult(Base):
    __tablename__ = "reconciliation_line_results"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, server_default=text("nextval('reconciliation_line_results_id_seq')"))
    run_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("reconciliation_runs.id", ondelete="CASCADE"), nullable=False)
    invoice_item_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("invoice_items.id", ondelete="RESTRICT"), nullable=False)
    po_item_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("purchase_order_items.id", ondelete="RESTRICT"))
    ordered_qty: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    received_qty_to_date: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    prior_invoiced_qty: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    invoiced_qty: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    allowed_qty: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    po_unit_price: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    invoice_unit_price: Mapped[Decimal | None] = mapped_column(Numeric(14, 4))
    expected_line_total: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    invoice_line_total: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    variance_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    line_status: Mapped[str] = mapped_column(String(20), nullable=False)

    run: Mapped["ReconciliationRun"] = relationship(back_populates="line_results")

    __table_args__ = (
        UniqueConstraint("run_id", "invoice_item_id", name="uq_reclr_run_item"),
        CheckConstraint(
            "line_status IN ('OK', 'WITHIN_TOLERANCE', 'DISCREPANCY', 'SKIPPED', 'UNMAPPED')",
            name="ck_reclr_status",
        ),
    )


class Discrepancy(Base):
    __tablename__ = "discrepancies"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, server_default=text("nextval('discrepancies_id_seq')"))
    run_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("reconciliation_runs.id", ondelete="CASCADE"), nullable=False)
    invoice_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("invoices.id", ondelete="RESTRICT"), nullable=False)
    invoice_item_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("invoice_items.id", ondelete="RESTRICT"))
    po_item_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("purchase_order_items.id", ondelete="RESTRICT"))
    kind: Mapped[str] = mapped_column(String(30), nullable=False)
    severity: Mapped[str] = mapped_column(String(10), nullable=False)
    expected_value: Mapped[Decimal | None] = mapped_column(Numeric)
    actual_value: Mapped[Decimal | None] = mapped_column(Numeric)
    amount_impact: Mapped[Decimal] = mapped_column(Numeric(14, 2), server_default=text("0"), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    related_invoice_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("invoices.id", ondelete="RESTRICT"))
    fingerprint: Mapped[str] = mapped_column(Text, nullable=False)
    resolution_status: Mapped[str] = mapped_column(String(20), server_default=text("'OPEN'"), nullable=False)
    reviewed_by: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="RESTRICT"))
    reviewed_at: Mapped[datetime.datetime | None] = mapped_column(TIMESTAMP(timezone=True))

    run: Mapped["ReconciliationRun"] = relationship(
        back_populates="discrepancies",
        foreign_keys=[run_id],
    )
    invoice: Mapped["Invoice"] = relationship(
        back_populates="discrepancies",
        foreign_keys=[invoice_id],
    )

    __table_args__ = (
        CheckConstraint(
            "kind IN ('QTY_NOT_RECEIVED', 'QTY_OVER_ORDERED', 'PRICE_MISMATCH', 'LINE_TOTAL_MISMATCH', "
            "'INVOICE_TOTAL_MISMATCH', 'VENDOR_MISMATCH', 'DUPLICATE_INVOICE', 'POSSIBLE_DUPLICATE', "
            "'UNMAPPED_LINE', 'PO_CANCELLED')",
            name="ck_disc_kind",
        ),
        CheckConstraint("severity IN ('CRITICAL', 'WARNING')", name="ck_disc_severity"),
        CheckConstraint("amount_impact >= 0", name="ck_disc_impact"),
        CheckConstraint("resolution_status IN ('OPEN', 'REVIEWED')", name="ck_disc_resolution"),
    )


class Approval(Base):
    __tablename__ = "approvals"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, server_default=text("nextval('approvals_id_seq')"))
    invoice_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("invoices.id", ondelete="RESTRICT"), unique=True, nullable=False)
    decision: Mapped[str] = mapped_column(String(20), nullable=False)
    decided_by: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    is_override: Mapped[bool] = mapped_column(Boolean, server_default=text("false"), nullable=False)
    override_reason: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=text("now()"), nullable=False
    )

    invoice: Mapped["Invoice"] = relationship(back_populates="approval")

    __table_args__ = (
        CheckConstraint("decision IN ('APPROVED', 'REJECTED')", name="ck_appr_decision"),
        CheckConstraint(
            "decision != 'REJECTED' OR (reason IS NOT NULL AND length(btrim(reason)) >= 10)",
            name="ck_appr_reject_reason",
        ),
        CheckConstraint(
            "NOT is_override OR (override_reason IS NOT NULL AND length(btrim(override_reason)) >= 20)",
            name="ck_appr_override_reason",
        ),
    )


class InvestigationNote(Base):
    __tablename__ = "investigation_notes"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, server_default=text("nextval('investigation_notes_id_seq')"))
    invoice_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("invoices.id", ondelete="RESTRICT"), nullable=False)
    discrepancy_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("discrepancies.id", ondelete="RESTRICT"))
    author_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=text("now()"), nullable=False
    )

    invoice: Mapped["Invoice"] = relationship(back_populates="notes_entries")

    __table_args__ = (
        CheckConstraint("length(btrim(body)) BETWEEN 1 AND 4000", name="ck_invnote_body"),
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, server_default=text("nextval('audit_logs_id_seq')"))
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    actor_user_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="RESTRICT"))
    actor_type: Mapped[str] = mapped_column(String(20), nullable=False)
    before: Mapped[dict | None] = mapped_column(JSONB)
    after: Mapped[dict | None] = mapped_column(JSONB)
    metadata_: Mapped[dict | None] = mapped_column("metadata", JSONB)
    created_at: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=text("now()"), nullable=False
    )

    __table_args__ = (
        CheckConstraint("actor_type IN ('USER', 'SYSTEM', 'ASSISTANT_READ')", name="ck_audit_actor"),
    )


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    title: Mapped[str | None] = mapped_column(String(255))
    invoice_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("invoices.id", ondelete="RESTRICT"))
    vendor_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("vendors.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=text("now()"), nullable=False
    )
    updated_at: Mapped[datetime.datetime | None] = mapped_column(TIMESTAMP(timezone=True))

    messages: Mapped[list["ConversationMessage"]] = relationship(back_populates="conversation", cascade="all, delete-orphan")


class ConversationMessage(Base):
    __tablename__ = "conversation_messages"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, server_default=text("nextval('conversation_messages_id_seq')"))
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    structured: Mapped[dict | None] = mapped_column(JSONB)
    tool_trace: Mapped[list | None] = mapped_column(JSONB)
    model: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=text("now()"), nullable=False
    )

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")

    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="ck_convmsg_role"),
    )
