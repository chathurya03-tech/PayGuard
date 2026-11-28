-- monthly_trends.sql
-- Purpose: Per-month invoice count and value, flagged count,
--          month-over-month change via LAG, using generate_series for empty months.
-- Uses: CTE, window functions (LAG), LEFT JOIN, generate_series
-- Parameters: :date_from (DATE, nullable), :date_to (DATE, nullable),
--             :vendor_id (BIGINT, nullable)

WITH date_range AS (
    SELECT
        COALESCE(:date_from::date, (SELECT MIN(invoice_date) FROM invoices), CURRENT_DATE - INTERVAL '12 months') AS start_date,
        COALESCE(:date_to::date, CURRENT_DATE) AS end_date
),
months AS (
    SELECT date_trunc('month', gs)::date AS month
    FROM date_range dr,
         generate_series(date_trunc('month', dr.start_date), date_trunc('month', dr.end_date), '1 month') gs
),
invoice_data AS (
    SELECT
        date_trunc('month', i.invoice_date)::date AS month,
        COUNT(*) AS invoice_count,
        COALESCE(SUM(i.total_amount), 0) AS invoice_value,
        COUNT(*) FILTER (WHERE i.status = 'FLAGGED') AS flagged_count
    FROM invoices i
    WHERE i.status <> 'REJECTED'
        AND (:date_from::date IS NULL OR i.invoice_date >= :date_from::date)
        AND (:date_to::date IS NULL OR i.invoice_date <= :date_to::date)
        AND (:vendor_id::bigint IS NULL OR i.vendor_id = :vendor_id::bigint)
    GROUP BY date_trunc('month', i.invoice_date)::date
)
SELECT
    to_char(m.month, 'YYYY-MM') AS month,
    COALESCE(d.invoice_count, 0) AS invoice_count,
    COALESCE(d.invoice_value, 0) AS invoice_value,
    COALESCE(d.flagged_count, 0) AS flagged_count,
    CASE
        WHEN LAG(d.invoice_value) OVER (ORDER BY m.month) IS NOT NULL
             AND LAG(d.invoice_value) OVER (ORDER BY m.month) > 0
        THEN ROUND(
            (COALESCE(d.invoice_value, 0) - LAG(d.invoice_value) OVER (ORDER BY m.month))
            * 100.0 / LAG(d.invoice_value) OVER (ORDER BY m.month), 2
        )
        ELSE NULL
    END AS mom_change_pct
FROM months m
LEFT JOIN invoice_data d ON d.month = m.month
ORDER BY m.month;
