# Architectural Decisions (`docs/decisions.md`)

| Topic | Decision |
|---|---|
| DB access style | SQLAlchemy 2.0 synchronous engine + `psycopg` 3 (`postgresql+psycopg://`). DB routes are plain `def`; only the AI assistant message route is `async def`, calling tool handlers via `anyio.to_thread.run_sync`. |
| ORM vs SQL | ORM models define schema & simple CRUD; reconciliation facts, duplicate detection, and analytics are explicit SQL in `backend/app/sql/*.sql` executed via `sqlalchemy.text()`. |
| Migrations | Hand-written Alembic migrations (`0001`–`0004`) supporting `upgrade head` and `downgrade base`. |
| Money & Precision | `NUMERIC(14,3)` for quantities, `NUMERIC(14,4)` for unit prices, `NUMERIC(14,2)` for amounts; `decimal.Decimal` (`ROUND_HALF_UP`) in Python; strings in JSON; `decimal.js` + `Intl.NumberFormat('en-IN')` in React. |
| Transaction Isolation & Locking | `READ COMMITTED` with global lock order: (1) `purchase_orders` `FOR UPDATE` (`lock_po`), (2) `invoices` `FOR UPDATE` ordered by `id` (`lock_invoice_context`, `lock_po_invoices`). |
| Reconciliation Split | `facts.py` (SQL facts), `rules.py` (pure functions, zero DB access), `engine.py` (persistence, `facts_hash` idempotency, fingerprint review carry-forward). |
| Roles & Auth | `approver` and `analyst` roles; `bcrypt` + PyJWT HS256 (8h); `localStorage` token storage (documented trade-off); in-memory per-IP login rate limit (single-process). |
| LLM Provider | `LLMProvider` protocol + `OpenAIProvider` (`AsyncOpenAI`) configurable via `OPENAI_MODEL` and `OPENAI_API_KEY`. Strict JSON schemas, `untrusted_text` sanitization, and `grounding.py` post-validation. |
