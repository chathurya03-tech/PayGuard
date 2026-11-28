-- dashboard_summary.sql
-- Purpose: Aggregate dashboard KPIs - counts per status, total invoice value,
--          open discrepancy value, outstanding approvals count.
-- Uses: FILTER clause, LEFT JOIN, subquery
-- Parameters: :date_from (DATE, nullable), :date_to (DATE, nullable),
--             :vendor_id (BIGINT, nullable), :status (TEXT, nullable)

SELECT
    COUNT(*) AS total_invoices,
    COUNT(*) FILTER (WHERE i.status = 'PENDING') AS pending_count,
    COUNT(*) FILTER (WHERE i.status = 'MATCHED') AS matched_count,
    COUNT(*) FILTER (WHERE i.status = 'FLAGGED') AS flagged_count,
    COUNT(*) FILTER (WHERE i.status = 'APPROVED') AS approved_count,
    COUNT(*) FILTER (WHERE i.status = 'REJECTED') AS rejected_count,
    COALESCE(SUM(i.total_amount), 0) AS total_invoice_value,
    COALESCE((
        SELECT SUM(d.amount_impact)
        FROM v_current_discrepancies d
        JOIN invoices fi ON fi.id = d.invoice_id AND fi.status = 'FLAGGED'
        WHERE d.resolution_status = 'OPEN'
            AND (:date_from::date IS NULL OR fi.invoice_date >= :date_from::date)
            AND (:date_to::date IS NULL OR fi.invoice_date <= :date_to::date)
            AND (:vendor_id::bigint IS NULL OR fi.vendor_id = :vendor_id::bigint)
    ), 0) AS open_discrepancy_value,
    COUNT(*) FILTER (WHERE i.status IN ('MATCHED', 'FLAGGED')) AS outstanding_approvals
FROM invoices i
WHERE (:date_from::date IS NULL OR i.invoice_date >= :date_from::date)
    AND (:date_to::date IS NULL OR i.invoice_date <= :date_to::date)
    AND (:vendor_id::bigint IS NULL OR i.vendor_id = :vendor_id::bigint)
    AND (:status::text IS NULL OR i.status = :status::text);
