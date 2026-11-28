"""Create all core tables.

Revision ID: 0001
Revises: None
Create Date: 2024-01-01 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. users
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger, primary_key=True, server_default=sa.text("nextval('users_id_seq')")),
        sa.Column("email", sa.String(255), unique=True, nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("is_active", sa.Boolean, server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True)),
        sa.CheckConstraint("email = lower(email)", name="ck_users_email_lowercase"),
        sa.CheckConstraint("role IN ('approver', 'analyst')", name="ck_users_role"),
    )

    # 2. vendors
    op.create_table(
        "vendors",
        sa.Column("id", sa.BigInteger, primary_key=True, server_default=sa.text("nextval('vendors_id_seq')")),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("email", sa.String(255)),
        sa.Column("phone", sa.String(50)),
        sa.Column("address", sa.Text),
        sa.Column("tax_id", sa.String(15)),
        sa.Column("status", sa.String(20), server_default=sa.text("'ACTIVE'"), nullable=False),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True)),
        sa.CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="ck_vendors_status"),
        sa.CheckConstraint(
            "email IS NULL OR email ~* '^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$'",
            name="ck_vendors_email_format",
        ),
        sa.CheckConstraint(
            "tax_id IS NULL OR tax_id ~ '^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$'",
            name="ck_vendors_gstin",
        ),
    )

    # 3. purchase_orders
    op.create_table(
        "purchase_orders",
        sa.Column("id", sa.BigInteger, primary_key=True, server_default=sa.text("nextval('purchase_orders_id_seq')")),
        sa.Column("po_number", sa.String(50), unique=True, nullable=False),
        sa.Column("vendor_id", sa.BigInteger, sa.ForeignKey("vendors.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("order_date", sa.Date, nullable=False),
        sa.Column("expected_delivery_date", sa.Date),
        sa.Column("status", sa.String(30), server_default=sa.text("'OPEN'"), nullable=False),
        sa.Column("total_amount", sa.Numeric(14, 2), server_default=sa.text("0"), nullable=False),
        sa.Column("notes", sa.Text),
        sa.Column("created_by", sa.BigInteger, sa.ForeignKey("users.id", ondelete="RESTRICT")),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True)),
        sa.CheckConstraint(
            "status IN ('OPEN', 'PARTIALLY_RECEIVED', 'FULLY_RECEIVED', 'CANCELLED')",
            name="ck_po_status",
        ),
        sa.CheckConstraint("total_amount >= 0", name="ck_po_total_amount"),
        sa.CheckConstraint(
            "expected_delivery_date IS NULL OR expected_delivery_date >= order_date",
            name="ck_po_delivery_after_order",
        ),
    )

    # 4. purchase_order_items (raw DDL for generated column)
    op.execute("""
        CREATE TABLE purchase_order_items (
            id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            po_id           BIGINT NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE,
            line_no         INTEGER NOT NULL,
            product_code    VARCHAR(100),
            description     TEXT NOT NULL,
            unit_of_measure VARCHAR(20) NOT NULL DEFAULT 'EA',
            ordered_quantity NUMERIC(14,3) NOT NULL,
            unit_price      NUMERIC(14,4) NOT NULL,
            line_total      NUMERIC(14,2) GENERATED ALWAYS AS (round(ordered_quantity * unit_price, 2)) STORED,
            CONSTRAINT uq_poi_po_line   UNIQUE (po_id, line_no),
            CONSTRAINT uq_poi_id_po     UNIQUE (id, po_id),
            CONSTRAINT ck_poi_qty_positive CHECK (ordered_quantity > 0),
            CONSTRAINT ck_poi_price_nonneg CHECK (unit_price >= 0)
        )
    """)

    # 5. goods_receipts
    op.create_table(
        "goods_receipts",
        sa.Column("id", sa.BigInteger, primary_key=True, server_default=sa.text("nextval('goods_receipts_id_seq')")),
        sa.Column("grn_number", sa.String(50), unique=True, nullable=False),
        sa.Column("po_id", sa.BigInteger, sa.ForeignKey("purchase_orders.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("receipt_date", sa.Date, nullable=False),
        sa.Column("received_by_user_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="RESTRICT")),
        sa.Column("notes", sa.Text),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("id", "po_id", name="uq_grn_id_po"),
    )

    # 6. goods_receipt_items (composite FKs)
    op.create_table(
        "goods_receipt_items",
        sa.Column("id", sa.BigInteger, primary_key=True, server_default=sa.text("nextval('goods_receipt_items_id_seq')")),
        sa.Column("grn_id", sa.BigInteger, nullable=False),
        sa.Column("po_id", sa.BigInteger, nullable=False),
        sa.Column("po_item_id", sa.BigInteger, nullable=False),
        sa.Column("received_quantity", sa.Numeric(14, 3), nullable=False),
        sa.UniqueConstraint("grn_id", "po_item_id", name="uq_gri_grn_poi"),
        sa.CheckConstraint("received_quantity > 0", name="ck_gri_qty_positive"),
        sa.ForeignKeyConstraint(
            ["grn_id", "po_id"],
            ["goods_receipts.id", "goods_receipts.po_id"],
            name="fk_gri_grn_po",
        ),
        sa.ForeignKeyConstraint(
            ["po_item_id", "po_id"],
            ["purchase_order_items.id", "purchase_order_items.po_id"],
            name="fk_gri_poi_po",
        ),
    )

    # 7. invoices (raw DDL for generated column)
    op.execute("""
        CREATE TABLE invoices (
            id                          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            invoice_number              VARCHAR(100) NOT NULL,
            invoice_number_normalized   TEXT GENERATED ALWAYS AS (upper(regexp_replace(invoice_number, '[^A-Za-z0-9]', '', 'g'))) STORED,
            vendor_id                   BIGINT NOT NULL REFERENCES vendors(id) ON DELETE RESTRICT,
            po_id                       BIGINT NOT NULL REFERENCES purchase_orders(id) ON DELETE RESTRICT,
            invoice_date                DATE NOT NULL,
            due_date                    DATE,
            subtotal                    NUMERIC(14,2) NOT NULL,
            tax_amount                  NUMERIC(14,2) NOT NULL,
            total_amount                NUMERIC(14,2) NOT NULL,
            status                      VARCHAR(20) NOT NULL DEFAULT 'PENDING',
            notes                       TEXT,
            created_by                  BIGINT REFERENCES users(id) ON DELETE RESTRICT,
            created_at                  TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at                  TIMESTAMPTZ,
            CONSTRAINT uq_invoice_vendor_number UNIQUE (vendor_id, invoice_number),
            CONSTRAINT ck_inv_status   CHECK (status IN ('PENDING', 'MATCHED', 'FLAGGED', 'APPROVED', 'REJECTED')),
            CONSTRAINT ck_inv_subtotal CHECK (subtotal >= 0),
            CONSTRAINT ck_inv_tax      CHECK (tax_amount >= 0),
            CONSTRAINT ck_inv_total    CHECK (total_amount >= 0),
            CONSTRAINT ck_inv_due_after_invoice CHECK (due_date IS NULL OR due_date >= invoice_date)
        )
    """)

    # 8. invoice_items
    op.create_table(
        "invoice_items",
        sa.Column("id", sa.BigInteger, primary_key=True, server_default=sa.text("nextval('invoice_items_id_seq')")),
        sa.Column("invoice_id", sa.BigInteger, sa.ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False),
        sa.Column("line_no", sa.Integer, nullable=False),
        sa.Column("po_item_id", sa.BigInteger, sa.ForeignKey("purchase_order_items.id", ondelete="RESTRICT")),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("quantity", sa.Numeric(14, 3), nullable=False),
        sa.Column("unit_price", sa.Numeric(14, 4), nullable=False),
        sa.Column("line_total", sa.Numeric(14, 2), nullable=False),
        sa.UniqueConstraint("invoice_id", "line_no", name="uq_ii_invoice_line"),
        sa.CheckConstraint("quantity > 0", name="ck_ii_qty_positive"),
        sa.CheckConstraint("unit_price >= 0", name="ck_ii_price_nonneg"),
        sa.CheckConstraint("line_total >= 0", name="ck_ii_total_nonneg"),
    )

    # 9. reconciliation_settings (singleton)
    op.create_table(
        "reconciliation_settings",
        sa.Column("id", sa.SmallInteger, primary_key=True),
        sa.Column("price_tolerance_pct", sa.Numeric(6, 3), server_default=sa.text("1.000"), nullable=False),
        sa.Column("price_tolerance_abs", sa.Numeric(14, 4), server_default=sa.text("0"), nullable=False),
        sa.Column("qty_tolerance_units", sa.Numeric(14, 3), server_default=sa.text("0"), nullable=False),
        sa.Column("amount_tolerance", sa.Numeric(14, 2), server_default=sa.text("0.01"), nullable=False),
        sa.Column("duplicate_window_days", sa.Integer, server_default=sa.text("7"), nullable=False),
        sa.Column("updated_by", sa.BigInteger, sa.ForeignKey("users.id", ondelete="RESTRICT")),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True)),
        sa.CheckConstraint("id = 1", name="ck_recsettings_singleton"),
        sa.CheckConstraint("duplicate_window_days >= 0", name="ck_recsettings_dupwindow"),
    )

    # 10. reconciliation_runs
    op.create_table(
        "reconciliation_runs",
        sa.Column("id", sa.BigInteger, primary_key=True, server_default=sa.text("nextval('reconciliation_runs_id_seq')")),
        sa.Column("invoice_id", sa.BigInteger, sa.ForeignKey("invoices.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("run_number", sa.Integer, nullable=False),
        sa.Column("trigger_reason", sa.String(50), nullable=False),
        sa.Column("triggered_by_user_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="RESTRICT")),
        sa.Column("result_status", sa.String(20), nullable=False),
        sa.Column("critical_count", sa.Integer, server_default=sa.text("0"), nullable=False),
        sa.Column("warning_count", sa.Integer, server_default=sa.text("0"), nullable=False),
        sa.Column("total_discrepancy_amount", sa.Numeric(14, 2), server_default=sa.text("0"), nullable=False),
        sa.Column("settings_snapshot", postgresql.JSONB),
        sa.Column("facts_hash", sa.String(64)),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("invoice_id", "run_number", name="uq_recrun_invoice_number"),
        sa.CheckConstraint(
            "trigger_reason IN ('INVOICE_CREATED', 'MANUAL', 'GRN_RECORDED', 'PO_CHANGED', 'SIBLING_INVOICE_CHANGED', 'PRE_APPROVAL_CHECK', 'SEED')",
            name="ck_recrun_trigger",
        ),
        sa.CheckConstraint("result_status IN ('MATCHED', 'FLAGGED')", name="ck_recrun_status"),
    )

    # 11. reconciliation_line_results
    op.create_table(
        "reconciliation_line_results",
        sa.Column("id", sa.BigInteger, primary_key=True, server_default=sa.text("nextval('reconciliation_line_results_id_seq')")),
        sa.Column("run_id", sa.BigInteger, sa.ForeignKey("reconciliation_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("invoice_item_id", sa.BigInteger, sa.ForeignKey("invoice_items.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("po_item_id", sa.BigInteger, sa.ForeignKey("purchase_order_items.id", ondelete="RESTRICT")),
        sa.Column("ordered_qty", sa.Numeric(14, 3)),
        sa.Column("received_qty_to_date", sa.Numeric(14, 3)),
        sa.Column("prior_invoiced_qty", sa.Numeric(14, 3)),
        sa.Column("invoiced_qty", sa.Numeric(14, 3)),
        sa.Column("allowed_qty", sa.Numeric(14, 3)),
        sa.Column("po_unit_price", sa.Numeric(14, 4)),
        sa.Column("invoice_unit_price", sa.Numeric(14, 4)),
        sa.Column("expected_line_total", sa.Numeric(14, 2)),
        sa.Column("invoice_line_total", sa.Numeric(14, 2)),
        sa.Column("variance_amount", sa.Numeric(14, 2)),
        sa.Column("line_status", sa.String(20), nullable=False),
        sa.UniqueConstraint("run_id", "invoice_item_id", name="uq_reclr_run_item"),
        sa.CheckConstraint(
            "line_status IN ('OK', 'WITHIN_TOLERANCE', 'DISCREPANCY', 'SKIPPED', 'UNMAPPED')",
            name="ck_reclr_status",
        ),
    )

    # 12. discrepancies
    op.create_table(
        "discrepancies",
        sa.Column("id", sa.BigInteger, primary_key=True, server_default=sa.text("nextval('discrepancies_id_seq')")),
        sa.Column("run_id", sa.BigInteger, sa.ForeignKey("reconciliation_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("invoice_id", sa.BigInteger, sa.ForeignKey("invoices.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("invoice_item_id", sa.BigInteger, sa.ForeignKey("invoice_items.id", ondelete="RESTRICT")),
        sa.Column("po_item_id", sa.BigInteger, sa.ForeignKey("purchase_order_items.id", ondelete="RESTRICT")),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("severity", sa.String(10), nullable=False),
        sa.Column("expected_value", sa.Numeric),
        sa.Column("actual_value", sa.Numeric),
        sa.Column("amount_impact", sa.Numeric(14, 2), server_default=sa.text("0"), nullable=False),
        sa.Column("message", sa.Text, nullable=False),
        sa.Column("related_invoice_id", sa.BigInteger, sa.ForeignKey("invoices.id", ondelete="RESTRICT")),
        sa.Column("fingerprint", sa.Text, nullable=False),
        sa.Column("resolution_status", sa.String(20), server_default=sa.text("'OPEN'"), nullable=False),
        sa.Column("reviewed_by", sa.BigInteger, sa.ForeignKey("users.id", ondelete="RESTRICT")),
        sa.Column("reviewed_at", postgresql.TIMESTAMP(timezone=True)),
        sa.CheckConstraint(
            "kind IN ('QTY_NOT_RECEIVED', 'QTY_OVER_ORDERED', 'PRICE_MISMATCH', 'LINE_TOTAL_MISMATCH', "
            "'INVOICE_TOTAL_MISMATCH', 'VENDOR_MISMATCH', 'DUPLICATE_INVOICE', 'POSSIBLE_DUPLICATE', "
            "'UNMAPPED_LINE', 'PO_CANCELLED')",
            name="ck_disc_kind",
        ),
        sa.CheckConstraint("severity IN ('CRITICAL', 'WARNING')", name="ck_disc_severity"),
        sa.CheckConstraint("amount_impact >= 0", name="ck_disc_impact"),
        sa.CheckConstraint("resolution_status IN ('OPEN', 'REVIEWED')", name="ck_disc_resolution"),
    )

    # 13. approvals
    op.create_table(
        "approvals",
        sa.Column("id", sa.BigInteger, primary_key=True, server_default=sa.text("nextval('approvals_id_seq')")),
        sa.Column("invoice_id", sa.BigInteger, sa.ForeignKey("invoices.id", ondelete="RESTRICT"), unique=True, nullable=False),
        sa.Column("decision", sa.String(20), nullable=False),
        sa.Column("decided_by", sa.BigInteger, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("reason", sa.Text),
        sa.Column("is_override", sa.Boolean, server_default=sa.text("false"), nullable=False),
        sa.Column("override_reason", sa.Text),
        sa.Column("decided_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("decision IN ('APPROVED', 'REJECTED')", name="ck_appr_decision"),
        sa.CheckConstraint(
            "decision != 'REJECTED' OR (reason IS NOT NULL AND length(btrim(reason)) >= 10)",
            name="ck_appr_reject_reason",
        ),
        sa.CheckConstraint(
            "NOT is_override OR (override_reason IS NOT NULL AND length(btrim(override_reason)) >= 20)",
            name="ck_appr_override_reason",
        ),
    )

    # 14. investigation_notes
    op.create_table(
        "investigation_notes",
        sa.Column("id", sa.BigInteger, primary_key=True, server_default=sa.text("nextval('investigation_notes_id_seq')")),
        sa.Column("invoice_id", sa.BigInteger, sa.ForeignKey("invoices.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("discrepancy_id", sa.BigInteger, sa.ForeignKey("discrepancies.id", ondelete="RESTRICT")),
        sa.Column("author_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("body", sa.Text, nullable=False),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("length(btrim(body)) BETWEEN 1 AND 4000", name="ck_invnote_body"),
    )

    # 15. audit_logs
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.BigInteger, primary_key=True, server_default=sa.text("nextval('audit_logs_id_seq')")),
        sa.Column("entity_type", sa.String(50), nullable=False),
        sa.Column("entity_id", sa.BigInteger, nullable=False),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("actor_user_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="RESTRICT")),
        sa.Column("actor_type", sa.String(20), nullable=False),
        sa.Column("before", postgresql.JSONB),
        sa.Column("after", postgresql.JSONB),
        sa.Column("metadata", postgresql.JSONB),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("actor_type IN ('USER', 'SYSTEM', 'ASSISTANT_READ')", name="ck_audit_actor"),
    )

    # 16. conversations (UUID PK)
    op.create_table(
        "conversations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", sa.BigInteger, sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("title", sa.String(255)),
        sa.Column("invoice_id", sa.BigInteger, sa.ForeignKey("invoices.id", ondelete="RESTRICT")),
        sa.Column("vendor_id", sa.BigInteger, sa.ForeignKey("vendors.id", ondelete="RESTRICT")),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True)),
    )

    # 17. conversation_messages
    op.create_table(
        "conversation_messages",
        sa.Column("id", sa.BigInteger, primary_key=True, server_default=sa.text("nextval('conversation_messages_id_seq')")),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("structured", postgresql.JSONB),
        sa.Column("tool_trace", postgresql.JSONB),
        sa.Column("model", sa.String(100)),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("role IN ('user', 'assistant')", name="ck_convmsg_role"),
    )


def downgrade() -> None:
    op.drop_table("conversation_messages")
    op.drop_table("conversations")
    op.drop_table("audit_logs")
    op.drop_table("investigation_notes")
    op.drop_table("approvals")
    op.drop_table("discrepancies")
    op.drop_table("reconciliation_line_results")
    op.drop_table("reconciliation_runs")
    op.drop_table("reconciliation_settings")
    op.drop_table("invoice_items")
    op.execute("DROP TABLE IF EXISTS invoices")
    op.drop_table("goods_receipt_items")
    op.drop_table("goods_receipts")
    op.execute("DROP TABLE IF EXISTS purchase_order_items")
    op.drop_table("purchase_orders")
    op.drop_table("vendors")
    op.drop_table("users")
