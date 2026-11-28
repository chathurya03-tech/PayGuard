-- vendor_discrepancy_rates.sql
-- Purpose: Vendors with >= 3 invoices whose flagged rate exceeds the overall average.
-- Uses: GROUP BY, HAVING, subquery, window functions (PERCENT_RANK)
-- Parameters: :date_from (DATE, nullable), :date_to (DATE, nullable)

WITH vendor_stats AS (
    SELECT
        v.id AS vendor_id,
        v.name AS vendor_name,
        COUNT(i.id) AS invoice_count,
        COUNT(i.id) FILTER (WHERE i.status = 'FLAGGED') AS flagged_count,
        CASE WHEN COUNT(i.id) > 0
            THEN ROUND(COUNT(i.id) FILTER (WHERE i.status = 'FLAGGED')::numeric / COUNT(i.id), 4)
            ELSE 0
        END AS flagged_rate
    FROM vendors v
    JOIN invoices i ON i.vendor_id = v.id AND i.status <> 'REJECTED'
    WHERE (:date_from::date IS NULL OR i.invoice_date >= :date_from::date)
        AND (:date_to::date IS NULL OR i.invoice_date <= :date_to::date)
    GROUP BY v.id, v.name
    HAVING COUNT(i.id) >= 3
),
overall AS (
    SELECT CASE WHEN COUNT(*) > 0
        THEN COUNT(*) FILTER (WHERE status = 'FLAGGED')::numeric / COUNT(*)
        ELSE 0
    END AS overall_rate
    FROM invoices
    WHERE status <> 'REJECTED'
        AND (:date_from::date IS NULL OR invoice_date >= :date_from::date)
        AND (:date_to::date IS NULL OR invoice_date <= :date_to::date)
)
SELECT
    vs.vendor_id,
    vs.vendor_name,
    vs.invoice_count,
    vs.flagged_count,
    vs.flagged_rate,
    PERCENT_RANK() OVER (ORDER BY vs.flagged_rate) AS percent_rank
FROM vendor_stats vs
CROSS JOIN overall o
WHERE vs.flagged_rate > o.overall_rate
ORDER BY vs.flagged_rate DESC;
