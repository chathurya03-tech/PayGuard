# LedgerPilot Architecture (`docs/architecture.md`)

## System Overview

```mermaid
flowchart LR
    UI["React + TypeScript + TanStack Query"] -->|JWT Bearer + REST JSON| API["FastAPI v1 Routers"]
    API --> SVC["Services (Unit of Work + Lock Order)"]
    SVC --> REC["Reconciliation Engine (facts.py -> rules.py -> engine.py)"]
    SVC --> SQL["Parameterized SQL Analytics (app/sql/*.sql)"]
    API -->|async def| LLM["LLM Orchestrator + Grounding"]
    LLM -->|anyio.to_thread.run_sync| TOOLS["9 Allowlisted Read-Only Tools"]
    LLM -->|AsyncOpenAI| OAI["OpenAI API"]
    REC --> DB[(PostgreSQL)]
    SQL --> DB
    TOOLS --> DB
```

## Entity-Relationship Summary

```mermaid
erDiagram
    vendors ||--o{ purchase_orders : supplies
    vendors ||--o{ invoices : bills
    purchase_orders ||--|{ purchase_order_items : contains
    purchase_orders ||--o{ goods_receipts : receives
    purchase_orders ||--o{ invoices : settles
    goods_receipts ||--|{ goods_receipt_items : records
    invoices ||--|{ invoice_items : lines
    invoices ||--o{ reconciliation_runs : evaluates
    reconciliation_runs ||--|{ reconciliation_line_results : compares
    reconciliation_runs ||--o{ discrepancies : flags
    invoices ||--o| approvals : decides
    invoices ||--o{ investigation_notes : annotates
```
