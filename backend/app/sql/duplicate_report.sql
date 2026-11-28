-- duplicate_report.sql
-- Purpose: Rows from v_invoice_duplicate_flags joined to both invoices.
-- Uses: views, self-joins
-- Parameters: :vendor_id (BIGINT, nullable), :date_from (DATE, nullable),
--             :date_to (DATE, nullable)

SELECT
    d.invoice_id,
    i1.invoice_number,
    i1.invoice_date,
    i1.total_amount,
    i1.status AS invoice_status,
    d.duplicate_of_invoice_id,
    i2.invoice_number AS duplicate_of_number,
    i2.invoice_date AS duplicate_of_date,
    i2.total_amount AS duplicate_of_total,
    v.name AS vendor_name,
    d.rule
FROM v_invoice_duplicate_flags d
JOIN invoices i1 ON i1.id = d.invoice_id
JOIN invoices i2 ON i2.id = d.duplicate_of_invoice_id
JOIN vendors v ON v.id = i1.vendor_id
WHERE (:vendor_id::bigint IS NULL OR i1.vendor_id = :vendor_id::bigint)
    AND (:date_from::date IS NULL OR i1.invoice_date >= :date_from::date)
    AND (:date_to::date IS NULL OR i1.invoice_date <= :date_to::date)
ORDER BY v.name, i1.invoice_date;
