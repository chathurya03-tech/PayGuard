"""Create triggers, views, and seed reconciliation_settings.

Revision ID: 0002
Revises: 0001
Create Date: 2024-01-01 00:00:01.000000
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# Tables that need the updated_at trigger
_UPDATED_AT_TABLES = [
    "users",
    "vendors",
    "purchase_orders",
    "invoices",
    "reconciliation_settings",
    "conversations",
]


def upgrade() -> None:
    # ── 1. set_updated_at() trigger function ─────────────────────────
    op.execute("""
        CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger AS $$
        BEGIN NEW.updated_at = now(); RETURN NEW; END;
        $$ LANGUAGE plpgsql;
    """)

    # ── 2. Apply updated_at trigger to relevant tables ───────────────
    for table in _UPDATED_AT_TABLES:
        op.execute(f"""
            CREATE TRIGGER trg_{table}_updated_at
            BEFORE UPDATE ON {table}
            FOR EACH ROW EXECUTE FUNCTION set_updated_at();
        """)

    # ── 3. Over-receipt constraint trigger ────────────────────────────
    op.execute("""
        CREATE OR REPLACE FUNCTION check_over_receipt() RETURNS trigger AS $$
        DECLARE
            total_received NUMERIC(14,3);
            ordered NUMERIC(14,3);
        BEGIN
            SELECT COALESCE(SUM(gri.received_quantity), 0)
            INTO total_received
            FROM goods_receipt_items gri
            WHERE gri.po_item_id = NEW.po_item_id;

            SELECT poi.ordered_quantity INTO ordered
            FROM purchase_order_items poi WHERE poi.id = NEW.po_item_id;

            IF total_received > ordered THEN
                RAISE EXCEPTION 'Over-receipt: received % exceeds ordered % for po_item_id %',
                    total_received, ordered, NEW.po_item_id;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
    """)
    op.execute("""
        CREATE TRIGGER trg_check_over_receipt
        AFTER INSERT ON goods_receipt_items
        FOR EACH ROW EXECUTE FUNCTION check_over_receipt();
    """)

    # ── 4. Append-only audit_logs trigger ─────────────────────────────
    op.execute("""
        CREATE OR REPLACE FUNCTION prevent_audit_mutation() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'audit_logs table is append-only: % not allowed', TG_OP;
        END;
        $$ LANGUAGE plpgsql;
    """)
    op.execute("""
        CREATE TRIGGER trg_audit_append_only
        BEFORE UPDATE OR DELETE ON audit_logs
        FOR EACH ROW EXECUTE FUNCTION prevent_audit_mutation();
    """)

    # ── 5. Views ──────────────────────────────────────────────────────

    # v_invoice_duplicate_flags
    op.execute("""
        CREATE OR REPLACE VIEW v_invoice_duplicate_flags AS
        WITH live AS (
            SELECT id, vendor_id, po_id, invoice_date, total_amount, invoice_number_normalized
            FROM invoices WHERE status <> 'REJECTED'
        ),
        by_number AS (
            SELECT id,
                FIRST_VALUE(id) OVER w AS first_id,
                ROW_NUMBER() OVER w AS rn
            FROM live
            WINDOW w AS (PARTITION BY vendor_id, invoice_number_normalized ORDER BY invoice_date, id)
        ),
        by_content AS (
            SELECT id, invoice_date,
                LAG(id) OVER w AS prev_id,
                LAG(invoice_date) OVER w AS prev_date
            FROM live
            WINDOW w AS (PARTITION BY vendor_id, po_id, total_amount ORDER BY invoice_date, id)
        )
        SELECT l.id AS invoice_id,
            CASE WHEN n.rn > 1 THEN n.first_id ELSE c.prev_id END AS duplicate_of_invoice_id,
            CASE WHEN n.rn > 1 THEN 'NUMBER' ELSE 'CONTENT' END AS rule
        FROM live l
        JOIN by_number n ON n.id = l.id
        JOIN by_content c ON c.id = l.id
        CROSS JOIN reconciliation_settings s
        WHERE n.rn > 1
            OR (c.prev_id IS NOT NULL AND l.invoice_date - c.prev_date <= s.duplicate_window_days);
    """)

    # v_current_reconciliation
    op.execute("""
        CREATE OR REPLACE VIEW v_current_reconciliation AS
        SELECT rr.id, rr.invoice_id, rr.run_number, rr.trigger_reason, rr.triggered_by_user_id,
               rr.result_status, rr.critical_count, rr.warning_count, rr.total_discrepancy_amount,
               rr.settings_snapshot, rr.facts_hash, rr.created_at
        FROM (
            SELECT *, ROW_NUMBER() OVER (PARTITION BY invoice_id ORDER BY run_number DESC) AS rn
            FROM reconciliation_runs
        ) rr WHERE rr.rn = 1;
    """)

    # v_current_discrepancies
    op.execute("""
        CREATE OR REPLACE VIEW v_current_discrepancies AS
        SELECT d.*
        FROM discrepancies d
        JOIN v_current_reconciliation vcr ON vcr.id = d.run_id;
    """)

    # ── 6. Seed reconciliation_settings ───────────────────────────────
    op.execute("""
        INSERT INTO reconciliation_settings
            (id, price_tolerance_pct, price_tolerance_abs, qty_tolerance_units, amount_tolerance, duplicate_window_days)
        VALUES (1, 1.000, 0, 0, 0.01, 7)
        ON CONFLICT (id) DO NOTHING;
    """)


def downgrade() -> None:
    # Drop views
    op.execute("DROP VIEW IF EXISTS v_current_discrepancies")
    op.execute("DROP VIEW IF EXISTS v_current_reconciliation")
    op.execute("DROP VIEW IF EXISTS v_invoice_duplicate_flags")

    # Drop triggers
    op.execute("DROP TRIGGER IF EXISTS trg_audit_append_only ON audit_logs")
    op.execute("DROP TRIGGER IF EXISTS trg_check_over_receipt ON goods_receipt_items")
    for table in reversed(_UPDATED_AT_TABLES):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_updated_at ON {table}")

    # Drop functions
    op.execute("DROP FUNCTION IF EXISTS prevent_audit_mutation()")
    op.execute("DROP FUNCTION IF EXISTS check_over_receipt()")
    op.execute("DROP FUNCTION IF EXISTS set_updated_at()")

    # Delete settings seed
    op.execute("DELETE FROM reconciliation_settings WHERE id = 1")
