# Query Performance & Benchmarking (`docs/query-performance.md`)

> **Environment Note:** PostgreSQL was not installed in the build sandbox, so live `EXPLAIN (ANALYZE, BUFFERS)` plans were not executed here. Run the commands below locally against your PostgreSQL instance to capture measured timings.

## Generating the 50,000-Invoice Benchmark Dataset

```bash
cd backend
python -m app.seed --perf 50000
```

## Queries to Benchmark

Run in `psql` against `ledgerpilot`:

```sql
-- 1. Monthly trends
EXPLAIN (ANALYZE, BUFFERS)
SELECT date_trunc('month', invoice_date), COUNT(*), SUM(total_amount)
FROM invoices WHERE status <> 'REJECTED' GROUP BY 1 ORDER BY 1;

-- 2. Vendor spend
EXPLAIN (ANALYZE, BUFFERS)
SELECT vendor_id, SUM(total_amount)
FROM invoices WHERE status <> 'REJECTED' GROUP BY vendor_id;

-- 3. Reconciliation facts
EXPLAIN (ANALYZE, BUFFERS)
SELECT * FROM invoice_items WHERE invoice_id = 1;
```

Key indexes supporting these queries (defined in `alembic/versions/0003_indexes.py`):
- `ix_invoices_vendor_date (vendor_id, invoice_date)`
- `ix_invoices_status_date (status, invoice_date)`
- `ix_invoices_po_id (po_id)`
- `ix_invoice_items_invoice_id (invoice_id)`
