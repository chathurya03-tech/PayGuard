# 💳 PayGuard

### AI-Powered Invoice Reconciliation & Exception Management Platform

PayGuard is a full-stack financial operations platform designed to automate supplier invoice verification, identify billing discrepancies, and streamline invoice approval workflows through a centralized dashboard.

The platform performs **three-way matching** between Purchase Orders (POs), Goods Receipt Notes (GRNs), and supplier invoices using SQL-driven business logic. It also integrates an LLM-powered investigation assistant that retrieves real financial records through predefined backend tools and explains discrepancies in natural language.

PayGuard helps businesses reduce manual invoice verification, detect overbilling, prevent duplicate invoices, and make invoice investigation more efficient.

---

## ✨ Features

### 📊 Intelligent Invoice Reconciliation

PayGuard automates the verification of supplier invoices against purchase orders and goods receipts.

The system compares:

- Ordered quantities against received quantities.
- Received quantities against invoiced quantities.
- Purchase order prices against invoice prices.
- Expected totals against billed totals.
- Vendor details and invoice references.

**Example:**

A purchase order specifies:

- 100 monitors ordered.
- Unit price: ₹10,000.

The goods receipt confirms:

- 95 monitors received.

The supplier invoice contains:

- 100 monitors billed.
- Unit price: ₹10,500.

PayGuard identifies:

- 5 units billed but not received.
- ₹500 difference in unit price per unit.
- An invoice amount exceeding the expected amount.

Features:

- Automated Three-Way Matching
- Quantity Discrepancy Detection
- Price Mismatch Detection
- Duplicate Invoice Detection
- Configurable Matching Tolerances
- Reconciliation Status Tracking
- Detailed Discrepancy Reports

---

### 🧾 Invoice Management

Manage supplier invoices through a centralized interface.

Features:

- Create and View Invoices
- Associate Invoices with Purchase Orders
- Manage Invoice Line Items
- Track Invoice Status
- View Reconciliation Results
- Filter Invoices by Vendor and Status
- Access Detailed Invoice Information

---

### 🏢 Purchase Order Management

Manage purchase orders and their associated line items.

Features:

- Create Purchase Orders
- Manage Multiple Line Items
- Record Ordered Quantities
- Track Unit Prices and Expected Totals
- Associate Orders with Vendors
- Monitor Purchase Order Status

---

### 📦 Goods Receipt Management

Record products received against existing purchase orders.

Features:

- Create Goods Receipt Notes (GRNs)
- Record Actual Received Quantities
- Support Partial Goods Receipts
- Maintain Multiple Receipts Against a Purchase Order
- Track Received Items
- Compare Received Quantities with Invoiced Quantities

---

### 🤖 AI-Powered Investigation Assistant

PayGuard integrates an LLM-powered assistant to help users investigate invoice discrepancies and understand financial records.

Users can ask natural-language questions such as:

```text
Why was invoice INV-102 flagged?

Show me the discrepancies in this invoice.

Are there any duplicate invoices?

What is the invoice history for this vendor?

Why is this invoice not eligible for approval?

Summarize all outstanding discrepancies.
```

The assistant uses predefined backend tools to retrieve actual records from PostgreSQL and generate context-aware explanations.

Features:

- OpenAI API Integration
- LLM Tool/Function Calling
- Context-Aware Invoice Investigation
- Database-Backed Responses
- Structured Tool Inputs and Outputs
- Conversation History
- Natural-Language Discrepancy Explanations

**Important:** The LLM does not directly execute arbitrary SQL or independently determine financial reconciliation results. Matching calculations and business decisions are handled by deterministic backend logic.

---

### 🚨 Exception Management

Identify, investigate, and resolve invoice discrepancies through a structured workflow.

Features:

- Centralized Exception Dashboard
- Discrepancy Categorization
- Detailed Investigation
- Review and Approval Workflow
- Invoice Rejection with Reasons
- Investigation Notes
- Exception Status Tracking
- Audit History

---

### 👥 Vendor Management

Maintain supplier information and monitor vendor-related financial activity.

Features:

- Vendor Information Management
- Vendor Invoice History
- Vendor Spending Overview
- Discrepancy Statistics

---

### 📈 Dashboard & SQL Analytics

A centralized dashboard provides insights into invoice processing and financial discrepancies.

Platform metrics include:

- Total Invoices
- Pending Invoices
- Matched Invoices
- Flagged Invoices
- Approved Invoices
- Total Invoice Value
- Total Discrepancy Value
- Pending Approvals
- Vendor Spending Overview
- Monthly Invoice Trends
- Discrepancy Distribution

All dashboard metrics are retrieved from actual PostgreSQL records using SQL queries.

---

### 🔐 Data Integrity & Transaction Management

PayGuard uses PostgreSQL relational database capabilities to maintain consistency across financial records.

Features:

- Relational Data Modeling
- Primary and Foreign Key Constraints
- Parameterized SQL Queries
- Database Transactions
- Transaction Rollbacks
- Row-Level Locking for Critical Operations
- Audit Logging
- Indexed Database Queries

---

## 🏛 System Architecture

```text
                    ┌──────────────────────┐
                    │       Frontend       │
                    │   React + TypeScript │
                    └──────────┬───────────┘
                               │
                               ▼
                    ┌──────────────────────┐
                    │     FastAPI Server   │
                    │    Python Backend   │
                    └──────────┬───────────┘
                               │
          ┌────────────────────┼────────────────────┐
          ▼                    ▼                    ▼

 ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐
 │ Invoice & Vendor│  │ Reconciliation  │  │ Exception &     │
 │ Management      │  │ Engine          │  │ Approval System │
 └────────┬────────┘  └────────┬────────┘  └────────┬────────┘
          │                    │                    │
          └────────────────────┼────────────────────┘
                               │
                 ┌─────────────┴──────────────┐
                 ▼                            ▼
       ┌──────────────────┐         ┌──────────────────┐
       │   PostgreSQL     │         │   AI Assistant   │
       │ Relational Data  │◄────────│  LLM + Tool      │
       │ & SQL Queries    │         │  Calling         │
       └──────────────────┘         └────────┬─────────┘
                                             │
                                             ▼
                                  ┌──────────────────────┐
                                  │ Predefined Backend   │
                                  │ Investigation Tools  │
                                  └──────────────────────┘
```

---

## 🛠 Tech Stack

### Frontend

- React
- TypeScript
- Vite
- Tailwind CSS
- TanStack Query
- Axios
- React Router
- decimal.js
- react-markdown
- Lucide React
- Vitest
- React Testing Library

### Backend

- Python
- FastAPI
- Pydantic v2
- SQLAlchemy
- Alembic
- Psycopg

### Database

- PostgreSQL
- SQL
- Parameterized SQL Queries
- Relational Database Design

### AI & LLM

- OpenAI API
- LLM Tool/Function Calling
- Structured Outputs
- Backend Tool Orchestration

### Testing & Development

- Pytest
- HTTPX
- Vitest
- React Testing Library
- Environment Variable Configuration
- Git

---

## 📊 Platform Capabilities

| Capability | Description |
|---|---|
| Invoice Reconciliation | Automated three-way matching of invoices, POs, and GRNs |
| Discrepancy Detection | Identifies quantity, price, and duplicate invoice issues |
| Invoice Management | Centralized supplier invoice management |
| Purchase Orders | Tracks ordered products, quantities, and prices |
| Goods Receipts | Records actual received quantities, including partial receipts |
| AI Investigation | Explains discrepancies using LLM-powered tool calling |
| Exception Management | Tracks and resolves flagged invoices |
| Approval Workflow | Supports invoice review, approval, and rejection |
| SQL Analytics | Generates financial reports using PostgreSQL queries |
| Audit Logging | Maintains a history of important business operations |

---

## 🗄 Database Design

PayGuard uses PostgreSQL as its primary relational database.

The database is organized around the following entities:

```text
vendors
   │
   ├────────────── purchase_orders
   │                       │
   │                       ├──────── purchase_order_items
   │                       │
   │                       └──────── goods_receipts
   │                                      │
   │                                      └── goods_receipt_items
   │
   └────────────── invoices
                           │
                           ├──────── invoice_items
                           │
                           ├──────── reconciliation_runs
                           │
                           ├──────── reconciliation_line_results
                           │
                           ├──────── discrepancies
                           │
                           └──────── approvals

reconciliation_settings

investigation_notes

audit_logs

conversations
      │
      └── conversation_messages
```

The schema uses relational constraints and indexes to maintain data integrity and support efficient querying.

SQL techniques used across the application include:

- INNER JOIN and LEFT JOIN
- GROUP BY and HAVING
- Common Table Expressions (CTEs)
- Subqueries
- Window Functions
- Aggregate Queries
- Duplicate Detection
- Transactions and Rollbacks
- Indexing and Query Optimization

---

## 📁 Project Structure

```text
PayGuard/
│
├── docs/
│   ├── architecture.md
│   ├── decisions.md
│   ├── sql-queries.md
│   ├── query-performance.md
│   └── assistant-evals.md
│
├── frontend/
│   ├── src/
│   │   ├── api/                # Axios client and interceptors
│   │   ├── components/         # Layout, Money, StatusBadge
│   │   ├── context/            # AuthContext, ToastContext
│   │   ├── lib/                # Decimal.js helpers, TanStack Query client
│   │   ├── pages/              # Dashboard, Invoices, InvoiceDetail,
│   │   │                       # POs, GRNs, Vendors, Exceptions,
│   │   │                       # Assistant, Reports, Settings
│   │   ├── test/               # Vitest and React Testing Library tests
│   │   └── types/              # TypeScript API types
│   │
│   └── package.json
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── v1/             # FastAPI v1 routers
│   │   ├── models/             # SQLAlchemy ORM models
│   │   ├── schemas/            # Pydantic v2 schemas
│   │   ├── repositories/       # Database access and row-lock helpers
│   │   │                       # including locks.py
│   │   ├── services/           # Business logic and transactions
│   │   ├── reconciliation/     # facts.py, rules.py, engine.py
│   │   ├── llm/                # Provider, orchestration, grounding,
│   │   │                       # sanitization and tools
│   │   ├── sql/                # Parameterized SQL query files
│   │   ├── seed/               # Database seeding module
│   │   ├── config.py
│   │   ├── db.py
│   │   ├── deps.py
│   │   ├── errors.py
│   │   ├── security.py
│   │   └── main.py
│   │
│   ├── alembic/                # Database migrations 0001–0004
│   ├── evals/                  # Assistant evaluation cases and runner
│   ├── scripts/                # End-to-end smoke testing
│   ├── tests/                  # Unit, integration, concurrency and LLM tests
│   ├── requirements.txt
│   └── requirements-dev.txt
│
├── .env.example
├── .gitignore
└── README.md
```

---

## 🚀 Local Setup

### Clone Repository

```bash
git clone https://github.com/your-username/PayGuard.git

cd PayGuard
```

### Configure PostgreSQL

Create the PostgreSQL databases:

```sql
CREATE DATABASE payguard;
CREATE DATABASE payguard_test;
```

Configure the database credentials and connection strings in the environment file.

### Configure Environment Variables

Create a `.env` file in the backend directory using the provided `.env.example` as a reference.

```env
DATABASE_URL=postgresql+psycopg://payguard:payguard@localhost:5432/payguard

TEST_DATABASE_URL=postgresql+psycopg://payguard:payguard@localhost:5432/payguard_test

JWT_SECRET=change-me-to-a-long-random-string-at-least-32-chars

CORS_ORIGINS=http://localhost:5173

OPENAI_API_KEY=your_openai_api_key

OPENAI_MODEL=gpt-4o-mini
```

Replace the example credentials and JWT secret with secure values appropriate for your environment.

### Start Backend

Open a terminal:

```bash
cd backend

python -m venv venv
```

Activate the virtual environment.

Install dependencies:

```bash
pip install -r requirements.txt -r requirements-dev.txt
```

Run database migrations:

```bash
alembic upgrade head
```

Load sample data:

```bash
python -m app.seed
```

Start the FastAPI server:

```bash
uvicorn app.main:app --reload
```

Backend URL:

```text
http://localhost:8000
```

API documentation:

```text
http://localhost:8000/docs
```

### Demo Credentials

The seeded application provides the following demo accounts:

| Role | Email | Password |
|---|---|---|
| Approver | approver@payguard.demo | Approver#2026 |
| Analyst | analyst@payguard.demo | Analyst#2026 |

### Start Frontend

Open a separate terminal:

```bash
cd frontend

npm install

npm run dev
```

Application URL:

```text
http://localhost:5173
```

---

## 🧪 Testing

PayGuard includes automated tests to verify its core business workflows.

### Backend Tests

Testing covers:

- Invoice creation and retrieval.
- Purchase order management.
- Goods receipt management.
- Three-way reconciliation.
- Quantity and price mismatch detection.
- Duplicate invoice detection.
- Approval and rejection workflows.
- Database transaction handling.
- Concurrency and row-locking behavior.
- LLM tool-calling orchestration.
- API validation and error handling.

Before running backend tests, ensure that the test database exists and has the latest migrations applied.

```bash
cd backend

alembic upgrade head
```

Make sure `TEST_DATABASE_URL` points to the test database, then execute:

```bash
pytest
```

### Frontend Tests

Frontend tests use Vitest and React Testing Library.

```bash
cd frontend

npm test
```

### End-to-End Smoke Test

Run the backend smoke test to verify the main application workflow:

```bash
cd backend

python scripts/smoke_e2e.py
```

### AI Assistant Evaluation

PayGuard includes a set of assistant evaluation cases to assess tool selection, response grounding, and answer correctness.

Run the evaluation suite using:

```bash
cd backend

python evals/run_evals.py
```

---

## 📚 Technical Documentation

Additional project documentation is available in the `docs/` directory:

| Document | Description |
|---|---|
| `architecture.md` | Overall system architecture and component interactions |
| `decisions.md` | Important architectural and implementation decisions |
| `sql-queries.md` | Parameterized SQL queries and their use cases |
| `query-performance.md` | Query performance considerations and optimization |
| `assistant-evals.md` | LLM assistant evaluation methodology and results |

---

## 📈 Future Improvements

- Automated Invoice Extraction Using OCR
- PDF Invoice Upload and Processing
- Advanced Vendor Risk Analysis
- Multi-Level Approval Workflows
- ERP and Accounting System Integrations
- Automated Payment Processing
- Advanced Financial Forecasting
- More Extensive LLM Evaluation
- Expanded Role-Based Access Control

---

## 👨‍💻 About PayGuard

PayGuard demonstrates the integration of relational database engineering, backend development, and LLM-powered automation in a practical financial operations use case.

It combines:

- PostgreSQL-Based Data Management
- Advanced SQL Querying
- Automated Three-Way Invoice Matching
- Deterministic Financial Validation
- LLM Tool/Function Calling
- Exception Investigation
- Human-in-the-Loop Approval Workflows
- Transaction-Safe Database Operations
- LLM Evaluation and Response Grounding

into a unified platform that simplifies invoice reconciliation and improves financial workflow efficiency.

---

## ⭐ Why PayGuard?

PayGuard goes beyond basic invoice management.

It combines **SQL-driven financial verification with LLM-powered investigation** to create a system that can identify discrepancies, retrieve relevant business records, and explain why an invoice requires attention.

By keeping financial calculations deterministic and using the LLM as a controlled investigation assistant, PayGuard brings together reliable database engineering and practical AI integration.
