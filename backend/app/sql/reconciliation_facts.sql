-- reconciliation_facts.sql
-- Purpose: Gather per-invoice-line facts for reconciliation.
-- Uses: CTEs, window functions (SUM OVER with ORDER BY for cumulative billing),
--       LEFT JOINs, duplicate exclusion via v_invoice_duplicate_flags view.
-- Parameters: :invoice_id (BIGINT)

WITH target AS (
    SELECT id, po_id FROM invoices WHERE id = :invoice_id
),
received AS (
    -- Cumulative received per PO item across ALL goods receipts of the PO
    SELECT gi.po_item_id, SUM(gi.received_quantity) AS received_qty
    FROM goods_receipt_items gi
    WHERE gi.po_id = (SELECT po_id FROM target)
    GROUP BY gi.po_item_id
),
counted AS (
    -- Invoice lines that count toward billing of PO items, with running total.
    -- Excludes REJECTED invoices and NUMBER-duplicate invoices.
    -- Ordered by (invoice_date, invoice_id) for deterministic cumulative billing.
    SELECT ii.id AS invoice_item_id, ii.quantity,
        SUM(ii.quantity) OVER (
            PARTITION BY ii.po_item_id
            ORDER BY i.invoice_date, i.id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cum_qty
    FROM invoice_items ii
    JOIN invoices i ON i.id = ii.invoice_id
    LEFT JOIN v_invoice_duplicate_flags d ON d.invoice_id = i.id AND d.rule = 'NUMBER'
    WHERE i.po_id = (SELECT po_id FROM target)
        AND i.status <> 'REJECTED'
        AND d.invoice_id IS NULL
        AND ii.po_item_id IS NOT NULL
)
SELECT ii.id AS invoice_item_id, ii.line_no, ii.description, ii.po_item_id,
    ii.quantity, ii.unit_price, ii.line_total,
    poi.po_id AS item_po_id, poi.ordered_quantity, poi.unit_price AS po_unit_price,
    COALESCE(r.received_qty, 0) AS received_qty,
    COALESCE(c.cum_qty - c.quantity, 0) AS prior_invoiced_qty
FROM invoice_items ii
LEFT JOIN purchase_order_items poi ON poi.id = ii.po_item_id
LEFT JOIN received r ON r.po_item_id = ii.po_item_id
LEFT JOIN counted c ON c.invoice_item_id = ii.id
WHERE ii.invoice_id = :invoice_id
ORDER BY ii.line_no;
