-- pending_approvals_aging.sql
-- Purpose: MATCHED and FLAGGED invoices bucketed by age with totals per vendor.
-- Uses: CASE, GROUP BY, ROLLUP
-- Parameters: :date_from (DATE, nullable), :date_to (DATE, nullable),
--             :vendor_id (BIGINT, nullable)

SELECT
    v.name AS vendor_name,
    COUNT(*) FILTER (WHERE CURRENT_DATE - i.invoice_date BETWEEN 0 AND 7) AS bucket_0_7,
    COUNT(*) FILTER (WHERE CURRENT_DATE - i.invoice_date BETWEEN 8 AND 30) AS bucket_8_30,
    COUNT(*) FILTER (WHERE CURRENT_DATE - i.invoice_date > 30) AS bucket_31_plus,
    COUNT(*) AS total
FROM invoices i
JOIN vendors v ON v.id = i.vendor_id
WHERE i.status IN ('MATCHED', 'FLAGGED')
    AND (:date_from::date IS NULL OR i.invoice_date >= :date_from::date)
    AND (:date_to::date IS NULL OR i.invoice_date <= :date_to::date)
    AND (:vendor_id::bigint IS NULL OR i.vendor_id = :vendor_id::bigint)
GROUP BY ROLLUP(v.name)
ORDER BY v.name NULLS LAST;
