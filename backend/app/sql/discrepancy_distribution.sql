-- discrepancy_distribution.sql
-- Purpose: Distribution of discrepancies by kind and severity: count and total amount.
-- Uses: GROUP BY, JOIN to v_current_discrepancies view
-- Parameters: :date_from (DATE, nullable), :date_to (DATE, nullable),
--             :vendor_id (BIGINT, nullable)

SELECT
    d.kind,
    d.severity,
    COUNT(*) AS count,
    COALESCE(SUM(d.amount_impact), 0) AS amount
FROM v_current_discrepancies d
JOIN invoices i ON i.id = d.invoice_id
WHERE i.status NOT IN ('REJECTED')
    AND (:date_from::date IS NULL OR i.invoice_date >= :date_from::date)
    AND (:date_to::date IS NULL OR i.invoice_date <= :date_to::date)
    AND (:vendor_id::bigint IS NULL OR i.vendor_id = :vendor_id::bigint)
GROUP BY d.kind, d.severity
ORDER BY amount DESC;
