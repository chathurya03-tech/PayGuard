"""Create all performance indexes.

Revision ID: 0003
Revises: 0002
Create Date: 2024-01-01 00:00:02.000000
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── invoices ──────────────────────────────────────────────────────
    op.create_index("ix_invoices_vendor_date", "invoices", ["vendor_id", "invoice_date"])
    op.create_index("ix_invoices_status_date", "invoices", ["status", "invoice_date"])
    op.create_index("ix_invoices_po_id", "invoices", ["po_id"])
    op.create_index("ix_invoices_invoice_date", "invoices", ["invoice_date"])
    op.create_index("ix_invoices_vendor_norm", "invoices", ["vendor_id", "invoice_number_normalized"])

    # ── invoice_items ─────────────────────────────────────────────────
    op.create_index("ix_invoice_items_invoice_id", "invoice_items", ["invoice_id"])
    op.create_index("ix_invoice_items_po_item_id", "invoice_items", ["po_item_id"])

    # ── purchase_orders ───────────────────────────────────────────────
    op.create_index("ix_po_vendor_order_date", "purchase_orders", ["vendor_id", "order_date"])

    # ── purchase_order_items ──────────────────────────────────────────
    op.create_index("ix_poi_po_id", "purchase_order_items", ["po_id"])

    # ── goods_receipts ────────────────────────────────────────────────
    op.create_index("ix_grn_po_id", "goods_receipts", ["po_id"])

    # ── goods_receipt_items ───────────────────────────────────────────
    op.create_index("ix_gri_po_item_id", "goods_receipt_items", ["po_item_id"])

    # ── reconciliation_runs (expression index – run_number DESC) ─────
    op.execute(
        "CREATE INDEX ix_recrun_invoice_run ON reconciliation_runs (invoice_id, run_number DESC)"
    )

    # ── discrepancies ─────────────────────────────────────────────────
    op.create_index("ix_disc_run_id", "discrepancies", ["run_id"])

    # partial index – open discrepancies by invoice
    op.execute(
        "CREATE INDEX ix_disc_invoice_open ON discrepancies (invoice_id) WHERE resolution_status = 'OPEN'"
    )

    op.create_index("ix_disc_kind_severity", "discrepancies", ["kind", "severity"])

    # ── audit_logs ────────────────────────────────────────────────────
    op.execute(
        "CREATE INDEX ix_audit_entity ON audit_logs (entity_type, entity_id, created_at DESC)"
    )
    op.execute(
        "CREATE INDEX ix_audit_created ON audit_logs (created_at DESC)"
    )

    # ── conversation_messages ─────────────────────────────────────────
    op.create_index("ix_convmsg_conv_id", "conversation_messages", ["conversation_id", "id"])

    # ── conversations ─────────────────────────────────────────────────
    op.execute(
        "CREATE INDEX ix_conv_user_updated ON conversations (user_id, updated_at DESC)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_conv_user_updated")
    op.drop_index("ix_convmsg_conv_id", table_name="conversation_messages")
    op.execute("DROP INDEX IF EXISTS ix_audit_created")
    op.execute("DROP INDEX IF EXISTS ix_audit_entity")
    op.drop_index("ix_disc_kind_severity", table_name="discrepancies")
    op.execute("DROP INDEX IF EXISTS ix_disc_invoice_open")
    op.drop_index("ix_disc_run_id", table_name="discrepancies")
    op.execute("DROP INDEX IF EXISTS ix_recrun_invoice_run")
    op.drop_index("ix_gri_po_item_id", table_name="goods_receipt_items")
    op.drop_index("ix_grn_po_id", table_name="goods_receipts")
    op.drop_index("ix_poi_po_id", table_name="purchase_order_items")
    op.drop_index("ix_po_vendor_order_date", table_name="purchase_orders")
    op.drop_index("ix_invoice_items_po_item_id", table_name="invoice_items")
    op.drop_index("ix_invoice_items_invoice_id", table_name="invoice_items")
    op.drop_index("ix_invoices_vendor_norm", table_name="invoices")
    op.drop_index("ix_invoices_invoice_date", table_name="invoices")
    op.drop_index("ix_invoices_po_id", table_name="invoices")
    op.drop_index("ix_invoices_status_date", table_name="invoices")
    op.drop_index("ix_invoices_vendor_date", table_name="invoices")
