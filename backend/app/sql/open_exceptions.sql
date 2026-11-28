-- open_exceptions.sql
-- Purpose: FLAGGED invoices with open critical and warning counts, total impact.
-- Uses: JOIN, aggregation, NOT EXISTS anti-join
-- Parameters: :date_from (DATE, nullable), :date_to (DATE, nullable),
--             :vendor_id (BIGINT, nullable), :kind (TEXT, nullable),
--             :severity (TEXT, nullable), :review_state (TEXT, nullable)

SELECT
    i.id AS invoice_id,
    i.invoice_number,
    v.name AS vendor_name,
    po.po_number,
    i.invoice_date,
    i.total_amount,
    i.status,
    COUNT(*) FILTER (WHERE d.severity = 'CRITICAL') AS open_critical_count,
    COUNT(*) FILTER (WHERE d.severity = 'WARNING') AS open_warning_count,
    COALESCE(SUM(d.amount_impact), 0) AS total_impact
FROM invoices i
JOIN vendors v ON v.id = i.vendor_id
JOIN purchase_orders po ON po.id = i.po_id
JOIN v_current_discrepancies d ON d.invoice_id = i.id
WHERE i.status = 'FLAGGED'
    AND (:date_from::date IS NULL OR i.invoice_date >= :date_from::date)
    AND (:date_to::date IS NULL OR i.invoice_date <= :date_to::date)
    AND (:vendor_id::bigint IS NULL OR i.vendor_id = :vendor_id::bigint)
    AND (:kind::text IS NULL OR d.kind = :kind::text)
    AND (:severity::text IS NULL OR d.severity = :severity::text)
    AND (:review_state::text IS NULL OR d.resolution_status = :review_state::text)
GROUP BY i.id, i.invoice_number, v.name, po.po_number, i.invoice_date, i.total_amount, i.status
ORDER BY i.invoice_date ASC;
