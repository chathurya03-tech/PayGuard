-- vendor_spend.sql
-- Purpose: Spend per vendor (non-rejected invoices), invoice count,
--          share of total, ranked by spend.
-- Uses: CTE, GROUP BY, window functions (RANK, SUM OVER)
-- Parameters: :date_from (DATE, nullable), :date_to (DATE, nullable),
--             :vendor_id (BIGINT, nullable)

WITH vendor_totals AS (
    SELECT
        v.id AS vendor_id,
        v.name AS vendor_name,
        COALESCE(SUM(i.total_amount), 0) AS spend,
        COUNT(i.id) AS invoice_count
    FROM vendors v
    LEFT JOIN invoices i ON i.vendor_id = v.id
        AND i.status <> 'REJECTED'
        AND (:date_from::date IS NULL OR i.invoice_date >= :date_from::date)
        AND (:date_to::date IS NULL OR i.invoice_date <= :date_to::date)
    WHERE v.status = 'ACTIVE'
        AND (:vendor_id::bigint IS NULL OR v.id = :vendor_id::bigint)
    GROUP BY v.id, v.name
)
SELECT
    vendor_id,
    vendor_name,
    spend,
    invoice_count,
    CASE WHEN SUM(spend) OVER () > 0
        THEN ROUND(spend * 100.0 / SUM(spend) OVER (), 2)
        ELSE 0
    END AS share_pct,
    RANK() OVER (ORDER BY spend DESC) AS rank
FROM vendor_totals
WHERE spend > 0
ORDER BY spend DESC;
