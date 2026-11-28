# SQL Analytics Queries (`docs/sql-queries.md`)

All analytical and reconciliation queries live in `backend/app/sql/` and are executed with bound parameters via `sqlalchemy.text()`.

1. **`reconciliation_facts.sql`**: Uses CTEs (`target`, `received`, `counted`), `SUM(...) OVER (PARTITION BY po_item_id ORDER BY invoice_date, id)`, `LEFT JOIN`s, and `v_invoice_duplicate_flags` to compute cumulative received and prior-invoiced quantities per invoice line.
2. **`dashboard_summary.sql`**: Uses `COUNT(*) FILTER (WHERE ...)` and a correlated subquery on `v_current_discrepancies` for KPIs.
3. **`vendor_spend.sql`**: Uses a CTE, `GROUP BY`, `SUM(...) OVER ()`, and `RANK() OVER (ORDER BY spend DESC)`.
4. **`monthly_trends.sql`**: Uses `generate_series` to include empty months, `date_trunc`, `LEFT JOIN`, and `LAG(...)` for month-over-month percentage change.
5. **`discrepancy_distribution.sql`**: Aggregates `v_current_discrepancies` by `kind` and `severity`.
6. **`vendor_discrepancy_rates.sql`**: Uses `HAVING COUNT(i.id) >= 3`, a baseline `overall` CTE subquery, and `PERCENT_RANK()`.
7. **`pending_approvals_aging.sql`**: Uses `CASE`/`FILTER` age buckets (`0–7`, `8–30`, `31+` days) with `GROUP BY ROLLUP(v.name)`.
8. **`open_exceptions.sql`**: Joins `invoices`, `vendors`, `purchase_orders`, and `v_current_discrepancies` ordered oldest-first.
9. **`duplicate_report.sql`**: Self-joins `invoices` through `v_invoice_duplicate_flags`.
10. **`recent_activity.sql`**: Joins `audit_logs` to `users` ordered by `created_at DESC`.
