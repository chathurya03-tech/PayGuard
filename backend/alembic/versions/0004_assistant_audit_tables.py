"""Add partial unique indexes and unique expression index.

Revision ID: 0004
Revises: 0003
Create Date: 2024-01-01 00:00:03.000000
"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Partial unique index on invoice_items: one PO item per invoice (when mapped)
    op.execute(
        "CREATE UNIQUE INDEX uq_ii_invoice_po_item "
        "ON invoice_items (invoice_id, po_item_id) "
        "WHERE po_item_id IS NOT NULL"
    )

    # Unique index on vendors: case-insensitive name uniqueness
    op.execute(
        "CREATE UNIQUE INDEX uq_vendors_lower_name "
        "ON vendors (lower(name))"
    )

    # Partial unique index on vendors: unique tax_id when present
    op.execute(
        "CREATE UNIQUE INDEX uq_vendors_tax_id "
        "ON vendors (tax_id) "
        "WHERE tax_id IS NOT NULL"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_vendors_tax_id")
    op.execute("DROP INDEX IF EXISTS uq_vendors_lower_name")
    op.execute("DROP INDEX IF EXISTS uq_ii_invoice_po_item")
