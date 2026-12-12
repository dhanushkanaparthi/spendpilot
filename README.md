# SpendPilot

> **Intelligent Procurement. Controlled Spending.**

SpendPilot is a Claude-connected procurement, vendor comparison, and purchase approval platform built for small and medium businesses (SMBs).

SpendPilot contains **no AI models, no LLM inference, no AI SDKs, and no AI API keys**. All AI reasoning (reading quotation PDFs/emails, extracting line items, comparing vendors) happens externally in the customer's own Claude account. Claude connects to SpendPilot via a remote **MCP (Model Context Protocol)** server to create real, structured draft purchase requests inside SpendPilot's persistent PostgreSQL database. From there, SpendPilot enforces deterministic budget validation, human-in-the-loop approvals, purchase order (PO) PDF generation, and an immutable audit trail.

---

## Core Workflow

1. Customer uploads vendor quotations (emails, PDFs, messages) to **Claude**.
2. Claude extracts pricing, line items, terms, and compares vendors.
3. Claude invokes SpendPilot's remote MCP server to create a structured **draft purchase request** with vendor quotations.
4. SpendPilot persists the records in **Supabase PostgreSQL**.
5. SpendPilot deterministically checks available **department budget** using integer minor-unit arithmetic (`amount_cents`).
6. A human manager opens the SpendPilot web app, reviews vendor quotes side-by-side, and can edit request details or select the preferred vendor.
7. The manager **approves** or **rejects** the request (transaction-safe; prevents duplicate approvals and over-budget deductions).
8. An approved request automatically generates a downloadable **Purchase Order PDF** (ReportLab).
9. Every significant action (MCP creation, edit, vendor selection, approval, rejection, PO generation) is recorded in the **Audit Log**.

---

## Architecture Overview

SpendPilot is designed as a **single deployable web service** on Render (free-tier compatible):

- **Frontend:** React + TypeScript + Vite + Tailwind CSS (built static assets served by FastAPI at `/`)
- **Backend REST API:** Python FastAPI (`/api/v1/*`)
- **Remote MCP Server:** FastMCP with Streamable HTTP transport (`stateless_http=True`, mounted at `/mcp`)
- **Shared Service Layer:** `backend/app/services/` — single source of truth used by both REST endpoints and MCP tools
- **Database:** Supabase PostgreSQL (SQLAlchemy 2.x + psycopg3)
- **PDF Generation:** ReportLab
- **Testing:** Pytest + HTTPX

See [ARCHITECTURE.md](./ARCHITECTURE.md) for the full schema, API contracts, MCP tool specifications, authentication design, and compatibility notes.

See [IMPLEMENTATION_PLAN.md](./IMPLEMENTATION_PLAN.md) for the 24-hour phased delivery plan (including an early deployed MCP connectivity spike).

---

## Project Structure

```text
spendpilot/
├── .env.example              # Environment variable placeholders (no secrets)
├── .gitignore
├── ARCHITECTURE.md           # System design, DB schema, REST & MCP specs, auth
├── IMPLEMENTATION_PLAN.md    # 24-hour phased roadmap & risk register
├── README.md
├── backend/
│   ├── app/
│   │   ├── api/              # FastAPI REST routers (/api/v1/...)
│   │   ├── core/             # Config, DB session, security, errors
│   │   ├── mcp_server/       # FastMCP server, tools, auth verification
│   │   ├── models/           # SQLAlchemy ORM models
│   │   ├── schemas/          # Pydantic v2 request/response schemas
│   │   ├── services/         # Shared deterministic business logic
│   │   └── utils/            # Currency helpers & ReportLab PO generator
│   └── tests/                # Pytest test suite
├── frontend/
│   ├── public/
│   └── src/
│       ├── components/       # Reusable UI & layout components
│       ├── pages/            # App views (Dashboard, Requests, Budgets, POs, Audit, MCP)
│       ├── lib/              # Typed API client, formatters, constants
│       └── hooks/            # Auth & data-fetching hooks
├── scripts/                  # Demo seed & MCP smoke-test scripts
└── docs/                     # Submission docs / screenshots / API notes
```

---

## Planned Environment Setup (Phase 2+)

> **Note:** Phase 1 only establishes architecture and documentation. Setup commands below will be runnable once Phase 2 and Phase 4 populate `backend/` and `frontend/`.

1. Copy `.env.example` to `.env` and fill in your local or Supabase PostgreSQL URL and secret keys.
2. Backend uses a Python virtual environment (recommended Python 3.12+ via `uv` or `python -m venv`).
3. Frontend uses Node.js and `npm`.
4. All secrets remain in environment variables and are never committed to Git.

---

## Current Status

| Phase | Status |
|---|---|
| **Phase 1: Architecture & Environment Setup** | Completed |
| **Phase 2: Database & Backend** | Completed |
| **Phase 3: MCP Server Integration** | Completed (live Render + Claude verified) |
| **Phase 4: Premium Frontend Development** | Completed (local build, typecheck, lint & tests verified) |
| **Phase 4.1: Post-Approval Budget Display Fix** | Completed (status-aware `BudgetValidationCard` + 5 regression tests) |
| Phase 5: Frontend Deployment & Final Polish | Pending |
| Phase 6: Security & Automated Testing | Not started (core backend pytest suite passing 12/12 on PostgreSQL) |
| Phase 7: GitHub & Online Deployment | Not started |
| Phase 8: Live Claude MCP Integration | Not started |
| Phase 9: Final End-to-End Verification | Not started |
| Phase 10: Documentation, Demo & Submission | Not started |

## Local Backend Commands (Phase 2)

```powershell
# Run Alembic migrations
cd backend
..\.venv\Scripts\alembic.exe upgrade head

# Seed fictional demo data (set SEED_DEMO_*_PASSWORD in .env first for demo accounts)
cd ..
.venv\Scripts\python.exe scripts\seed.py

# Start FastAPI locally
.venv\Scripts\uvicorn.exe app.main:app --reload --host 0.0.0.0 --port 8000 --app-dir backend

# Run automated PostgreSQL tests (isolated temporary schema)
.venv\Scripts\pytest.exe backend\tests -v
```

---

## License & Demo Data

All demonstration budgets, vendors, users, and purchase requests use **fictional data** created solely for the Volopay Product & Tech hiring assignment.
