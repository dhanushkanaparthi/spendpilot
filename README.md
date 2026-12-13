# SpendPilot

> **Intelligent Procurement. Controlled Spending.**

SpendPilot is a Claude-connected procurement, vendor quotation comparison, budget control, and human-in-the-loop purchase approval platform built for small and medium businesses (SMBs).

**Zero AI inside SpendPilot:** SpendPilot contains **no AI models, no LLM inference, no AI SDKs, and no AI API keys**. All AI reasoning (reading vendor PDFs, emails, and messages; extracting line items; comparing vendors) runs externally in the customer's own Claude account. Claude connects to SpendPilot through a secured remote **Model Context Protocol (MCP)** server to create real, persistent draft purchase requests in Supabase PostgreSQL.

---

## Live Deployment

- **Frontend Web App (Render Static Site):** https://spendpilot-k2ko.onrender.com
- **Backend API & MCP Server (Render):** https://spendpilot-api.onrender.com
- **Swagger OpenAPI Docs:** https://spendpilot-api.onrender.com/docs
- **Health Check:** https://spendpilot-api.onrender.com/api/v1/health
- **Remote MCP Endpoint (Streamable HTTP, Bearer Auth):** `https://spendpilot-api.onrender.com/mcp`

> Note: Render free-tier web services sleep after inactivity. Opening `/api/v1/health` once wakes the service in ~30–50 seconds.

---

## Problem Statement & Solution

**Problem:** SMB finance and operations teams receive vendor quotations across scattered emails, PDFs, and messages. Manually extracting line items, comparing totals/taxes/terms, checking department budgets, routing approvals, and issuing purchase orders is slow, error-prone, and lacks auditability.

**Solution:** SpendPilot pairs external Claude reasoning with deterministic backend financial controls:
1. Upload vendor quotations to **Claude**.
2. Claude checks remaining department budgets and extracts structured line items, taxes, and commercial terms.
3. Claude creates a persistent **`DRAFT` purchase request** via SpendPilot's remote MCP server (`source=MCP_CLAUDE`).
4. Finance managers open **SpendPilot**, review competing quotations side-by-side (lowest cost highlighted, potential savings shown), edit if needed, manually select the preferred vendor, and submit.
5. An authorized **Manager or Admin** approves (transaction-safe budget deduction + automatic **ReportLab PO PDF**) or rejects (mandatory reason, zero budget deducted).
6. Every action across both Claude MCP and the Web UI is recorded in an immutable **Audit Trail**.

---

## Key Features

- **Executive Overview Dashboard:** Live KPIs, Recharts department budget utilization bar chart, purchase request status donut chart, and recent audit activity.
- **Departments & Budgets:** Real-time allocated, spent, and available balances with Indian currency formatting (`₹6,00,000.00`), utilization progress bars, and Admin-only budget management.
- **Purchase Requests:** Searchable/filterable table with `MCP_CLAUDE` vs `WEB_UI` source badges, draft creation, editing, and strict lifecycle (`DRAFT → PENDING_APPROVAL → APPROVED | REJECTED`).
- **Vendor Quotation Comparison:** Side-by-side quote comparison with line items, GST/tax, delivery lead time, payment & warranty terms, lowest-cost highlight, potential savings, and manual human selection.
- **Status-Aware Budget Validation:** Prospective `Budget Validation` (available, proposed, projected remaining/shortfall) on `DRAFT`/`PENDING_APPROVAL`, and historical `Budget Impact` (`Budget Deducted`, final approved amount, current live remaining balance — never double-subtracted) on `APPROVED` requests.
- **Human-in-the-Loop Approval Center:** Manager/Admin queue with confirmation modals, server-side budget enforcement, and row-level locking (`SELECT ... FOR UPDATE`).
- **Purchase Orders & PDF Generation:** Automatically generates unique POs (`UNIQUE(purchase_request_id)`) with downloadable A4 **ReportLab** PDFs.
- **Immutable Audit Logs:** Read-only trail differentiating `MCP_CLIENT`, `USER`, and `SYSTEM` actions.
- **MCP Integration Console:** Live backend health, safe endpoint metadata, read-only vs draft-write tool classifications, and security boundaries (zero secrets exposed).

---

## Technology Stack

| Layer | Technology |
|---|---|
| **Frontend** | React 18, TypeScript, Vite 6, Tailwind CSS 3, React Router 6, TanStack Query 5, Recharts, Lucide React |
| **Backend API** | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic |
| **Remote MCP Server** | Official Python `mcp` SDK (`FastMCP`, Streamable HTTP, `stateless_http=True`, `json_response=True`) |
| **Database** | Supabase PostgreSQL 17 (`psycopg` v3, SSL enforced) |
| **Auth & Security** | JWT (`HS256`), Argon2id (`argon2-cffi`), constant-time Bearer token auth (`hmac.compare_digest`), DNS rebinding protection |
| **PDF Generation** | ReportLab |
| **Testing** | Pytest + HTTPX + official MCP Python client (`backend/`), Vitest + React Testing Library (`frontend/`) |
| **Hosting** | Render (Backend + MCP), Supabase (PostgreSQL), Render Static Site / Vercel (Frontend) |

---

## System Architecture

See [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md) for full Mermaid diagrams covering overall architecture, Claude MCP communication, PR & approval lifecycle, and budget validation + PO generation.

```text
External Claude Account ──HTTPS Streamable HTTP──► /mcp (Bearer Auth + DNS Rebinding Guard)
Browser (Finance Team)  ──HTTPS REST + JWT──────► /api/v1/* (FastAPI + RBAC)
                                                      │
                                           Shared Service Layer (Python)
                                      (Decimal / Integer Minor-Unit Math)
                                                      │
                                        Supabase PostgreSQL 17 (SSL)
                                     (SELECT FOR UPDATE + UNIQUE PO FK)
```

---

## Claude MCP Integration (6 Exposed Tools)

| Tool | Classification | Purpose |
|---|---|---|
| `list_departments` | Read-Only | List departments, codes, currency, total/spent/available budgets |
| `check_department_budget` | Read-Only | Check whether a proposed amount fits remaining budget (no DB write) |
| `list_purchase_requests` | Read-Only | Filter PRs by `status` and `department_code` (bounded limit 1–50) |
| `get_purchase_request` | Read-Only | Fetch full PR details, vendor quotes, budget check, selection, and PO |
| `create_purchase_request` | Write (Draft Only) | Create persistent `DRAFT` PR (`source=MCP_CLAUDE`) with quotes & `idempotency_key` |
| `add_vendor_quote` | Write (Draft Only) | Add a competing quote to an existing `DRAFT` PR only |

### Human-in-the-Loop Security Model
Claude **cannot**: approve requests, reject requests, modify department budgets, create admin/user accounts, issue purchase orders directly, delete financial records, or execute SQL. Quotation text and recommendation notes are treated strictly as untrusted data.

See [docs/MCP_INTEGRATION.md](./docs/MCP_INTEGRATION.md) and [docs/SECURITY.md](./docs/SECURITY.md) for details.

---

## Local Installation & Setup

### Prerequisites
- Python `3.12` (recommended via `uv`)
- Node.js `20+` and `npm`
- A PostgreSQL database (e.g., Supabase free-tier Session Pooler)

### 1. Environment Configuration
Copy `.env.example` to `.env` at the repository root and configure placeholders privately (**never commit `.env`**):

```env
APP_ENV=development
APP_NAME=SpendPilot
APP_BASE_URL=http://localhost:8000
CORS_ORIGINS=http://localhost:5173,http://localhost:8000
DATABASE_URL=postgresql+psycopg://postgres:YOUR_PASSWORD@YOUR_HOST:5432/postgres?sslmode=require
JWT_SECRET_KEY=REPLACE_WITH_SECURE_RANDOM_SECRET
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=1440
MCP_AUTH_MODE=bearer
MCP_BEARER_TOKEN=REPLACE_WITH_LONG_RANDOM_MCP_TOKEN
MCP_PUBLIC_URL=https://your-spendpilot-service.onrender.com/mcp
SEED_DEMO_ADMIN_EMAIL=admin@spendpilot.demo
SEED_DEMO_ADMIN_PASSWORD=REPLACE_WITH_DEMO_PASSWORD
SEED_DEMO_MANAGER_EMAIL=manager@spendpilot.demo
SEED_DEMO_MANAGER_PASSWORD=REPLACE_WITH_DEMO_PASSWORD
SEED_DEMO_REQUESTER_EMAIL=requester@spendpilot.demo
SEED_DEMO_REQUESTER_PASSWORD=REPLACE_WITH_DEMO_PASSWORD
```

For the frontend, copy `frontend/.env.example` to `frontend/.env.local`:
```env
VITE_API_BASE_URL=http://localhost:8000
```

### 2. Backend & MCP Server
```powershell
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -r backend\requirements.txt

cd backend
..\.venv\Scripts\alembic.exe upgrade head
cd ..
.venv\Scripts\python.exe scripts\seed.py

.venv\Scripts\uvicorn.exe app.main:app --reload --host 0.0.0.0 --port 8000 --app-dir backend
```

### 3. Frontend
```powershell
cd frontend
npm ci
npm run dev
```
Open `http://localhost:5173`.

---

## Testing Instructions

```powershell
# Backend & MCP protocol tests (runs against an isolated temporary PostgreSQL schema)
.venv\Scripts\pytest.exe backend\tests -v --tb=short

# Frontend typecheck, lint, unit tests, and production build
cd frontend
npm run typecheck
npm run lint
npm test
npm run build
```

See [docs/TEST_RESULTS.md](./docs/TEST_RESULTS.md) for verified test outputs and counts.

---

## Deployment Details

- **Backend & MCP (`render.yaml`):** Render Web Service (`rootDir: backend`, Python `3.12.8`, `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health check `/api/v1/health`).
- **Database:** Supabase PostgreSQL (Session Pooler IPv4-compatible URI with SSL).
- **Frontend:** Deploy `frontend/` as a **Render Static Site** or **Vercel** project (`npm ci && npm run build`, publish `dist`, env `VITE_API_BASE_URL=https://spendpilot-api.onrender.com`). SPA routing is included via `frontend/public/_redirects` and `frontend/vercel.json`. Add the frontend URL to `CORS_ORIGINS` on the backend service.

---

## Project Limitations

- Remote MCP auth uses a static Bearer token (`MCP_BEARER_TOKEN`), which works cleanly for single-tenant demos and Claude custom connectors supporting API-key headers. Multi-tenant production deployments should layer OAuth 2.1 (e.g., Auth0 / ScaleKit / WorkOS) in front of `/mcp`.
- ReportLab's built-in Helvetica font uses `INR ` prefix instead of the `₹` glyph inside PDFs to guarantee cross-platform glyph rendering.
- Render free-tier instances sleep after inactivity, causing an initial cold start on the first request.
- Frontend uses `localStorage` for demo JWT convenience; enterprise deployments should move to `HttpOnly; Secure; SameSite` cookies with CSRF protection.

---

## Submission Documentation

- [docs/PROJECT_SUMMARY.md](./docs/PROJECT_SUMMARY.md)
- [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)
- [docs/SECURITY.md](./docs/SECURITY.md)
- [docs/TEST_RESULTS.md](./docs/TEST_RESULTS.md)
- [docs/DEMO_SCRIPT.md](./docs/DEMO_SCRIPT.md)
- [docs/SUBMISSION_CHECKLIST.md](./docs/SUBMISSION_CHECKLIST.md)
- [docs/MCP_INTEGRATION.md](./docs/MCP_INTEGRATION.md)

*All demonstration data (budgets, vendors, users, and purchase requests) is fictional and created solely for the Volopay Product & Tech hiring assignment.*
