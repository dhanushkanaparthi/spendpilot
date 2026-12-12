# SpendPilot — Architecture Specification

**Tagline:** Intelligent Procurement. Controlled Spending.  
**Constraint:** Zero AI models, zero LLM inference, zero AI SDKs, and zero AI API keys inside SpendPilot.

---

## 1. System Architecture (Single Deployable Web Service)

To minimize operational complexity, eliminate CORS headaches in production, and stay within free-tier hosting limits on Render, SpendPilot runs as a **single FastAPI ASGI web service** that serves three concerns:

```text
                        ┌────────────────────────────────────┐
                        │     External Claude Account        │
                        │  (PDF reading, extraction, reasoning)
                        └─────────────────┬──────────────────┘
                                          │ HTTPS + Streamable HTTP (JSON-RPC)
                                          │ Auth: Bearer / OAuth 2.1 (see §6)
                                          ▼
┌─────────────────┐     ┌────────────────────────────────────┐
│  Browser (SMB   │     │   Render Web Service (FastAPI)     │
│  Finance Team)  ├────►│  ├── /            (React SPA dist) │
│                 │HTTPS│  ├── /api/v1/*    (REST API)       │
└─────────────────┘     │  └── /mcp         (FastMCP HTTP)   │
                        │                                    │
                        │        ┌──────────────────┐        │
                        │        │  Shared Service   │        │
                        │        │  Layer (Python)   │        │
                        │        │  - Budget rules   │        │
                        │        │  - PR lifecycle   │        │
                        │        │  - PO generation  │        │
                        │        │  - Audit logging  │        │
                        │        └────────┬─────────┘        │
                        └─────────────────┼──────────────────┘
                                          │ SQLAlchemy 2.x (psycopg3)
                                          │ Transaction-safe (SELECT FOR UPDATE)
                                          ▼
                        ┌────────────────────────────────────┐
                        │   Supabase PostgreSQL (Free Tier)  │
                        │   (Persistent relational storage)  │
                        └────────────────────────────────────┘
```

### Key Architectural Decisions

1. **Shared Service Layer:** Both `backend/app/api/` (REST) and `backend/app/mcp_server/` (MCP tools) call the exact same functions in `backend/app/services/`. Business rules, currency math, status transitions, and audit logging are never duplicated.
2. **Single-Process FastMCP Mount:** Mount `mcp.streamable_http_app()` at `/mcp` inside FastAPI using `stateless_http=True, json_response=True`, wiring `mcp.session_manager.run()` into FastAPI's `lifespan` context manager via `AsyncExitStack`.
3. **Money Precision:** All monetary values in PostgreSQL are stored as **integer minor units** (`BIGINT`, e.g., `*_minor` for INR/USD/EUR where 100 paise/cents = 1.00 unit) alongside an ISO-4217 `currency` code (default **`INR`**). Input parsing uses Python `Decimal` with strict `mode="before"` float rejection; floating-point `float` is forbidden for monetary calculations.
4. **No AI Infrastructure:** SpendPilot performs purely deterministic validation, state transitions, aggregation, and PDF rendering.

---

## 2. Database Schema (PostgreSQL)

All tables use UUID primary keys (or PostgreSQL `gen_random_uuid()`), `created_at` / `updated_at` UTC timestamps (`TIMESTAMPTZ`), and foreign-key constraints.

### Entities & Relationships

```text
users (1) ──────< purchase_requests (N)
departments (1) ──< purchase_requests (N)
purchase_requests (1) ──< vendor_quotes (N)
vendor_quotes (1) ──────< quote_line_items (N)
purchase_requests (1) ── (0..1) purchase_orders
purchase_requests (0..1) ─< audit_logs (N)
users (1) ──────< mcp_api_keys (N)   [optional fallback / service token management]
```

### Table Definitions

1. **`users`**
   - `id` `UUID PK`
   - `email` `VARCHAR(255) UNIQUE NOT NULL`
   - `full_name` `VARCHAR(150) NOT NULL`
   - `password_hash` `VARCHAR(255) NOT NULL` (Argon2id or bcrypt)
   - `role` `VARCHAR(30) NOT NULL CHECK (role IN ('ADMIN', 'MANAGER', 'REQUESTER', 'VIEWER'))`
   - `department_id` `UUID FK -> departments.id NULL`
   - `is_active` `BOOLEAN NOT NULL DEFAULT TRUE`
   - `created_at`, `updated_at` `TIMESTAMPTZ`

2. **`departments`**
   - `id` `UUID PK`
   - `code` `VARCHAR(30) UNIQUE NOT NULL` (e.g., `ENG`, `MKT`, `OPS`, `FIN`)
   - `name` `VARCHAR(120) NOT NULL`
   - `currency` `CHAR(3) NOT NULL DEFAULT 'USD'`
   - `total_budget_cents` `BIGINT NOT NULL CHECK (total_budget_cents >= 0)`
   - `spent_budget_cents` `BIGINT NOT NULL DEFAULT 0 CHECK (spent_budget_cents >= 0)`
   - `fiscal_period` `VARCHAR(30) NOT NULL` (e.g., `2026-Q4` or `FY2026`)
   - `created_at`, `updated_at` `TIMESTAMPTZ`
   - *Invariant:* `spent_budget_cents <= total_budget_cents` (enforced inside DB transaction with `SELECT ... FOR UPDATE`).

3. **`purchase_requests`**
   - `id` `UUID PK`
   - `request_number` `VARCHAR(40) UNIQUE NOT NULL` (e.g., `PR-2026-0001`)
   - `title` `VARCHAR(200) NOT NULL`
   - `description` `TEXT`
   - `category` `VARCHAR(80) NOT NULL` (e.g., `Software`, `Hardware`, `Cloud`, `Services`)
   - `department_id` `UUID FK -> departments.id NOT NULL`
   - `requester_id` `UUID FK -> users.id NULL`
   - `source` `VARCHAR(20) NOT NULL CHECK (source IN ('MCP_CLAUDE', 'WEB_UI'))`
   - `status` `VARCHAR(30) NOT NULL CHECK (status IN ('DRAFT', 'PENDING_APPROVAL', 'APPROVED', 'REJECTED', 'CANCELLED'))`
   - `currency` `CHAR(3) NOT NULL DEFAULT 'USD'`
   - `estimated_amount_cents` `BIGINT NOT NULL CHECK (estimated_amount_cents >= 0)`
   - `selected_quote_id` `UUID NULL` (FK added after `vendor_quotes` creation, points to chosen quote)
   - `approved_amount_cents` `BIGINT NULL CHECK (approved_amount_cents >= 0)`
   - `approved_by_id` `UUID FK -> users.id NULL`
   - `approved_at` `TIMESTAMPTZ NULL`
   - `rejected_by_id` `UUID FK -> users.id NULL`
   - `rejected_at` `TIMESTAMPTZ NULL`
   - `rejection_reason` `TEXT NULL`
- `recommendation_notes` `TEXT NULL` (external text notes submitted by Claude; no AI runs in SpendPilot)
- `idempotency_key` `VARCHAR(120) UNIQUE NULL` (prevents duplicate PR creation on MCP retries; added in migration `0002_pr_idempotency_key`)
   - `created_at`, `updated_at` `TIMESTAMPTZ`

4. **`vendor_quotes`**
   - `id` `UUID PK`
   - `purchase_request_id` `UUID FK -> purchase_requests.id ON DELETE CASCADE NOT NULL`
   - `vendor_name` `VARCHAR(180) NOT NULL`
   - `vendor_email` `VARCHAR(255) NULL`
   - `quote_reference` `VARCHAR(100) NULL`
   - `currency` `CHAR(3) NOT NULL DEFAULT 'USD'`
   - `subtotal_cents` `BIGINT NOT NULL CHECK (subtotal_cents >= 0)`
   - `tax_cents` `BIGINT NOT NULL DEFAULT 0 CHECK (tax_cents >= 0)`
   - `total_cents` `BIGINT NOT NULL CHECK (total_cents >= 0)`
   - `delivery_days` `INTEGER NULL CHECK (delivery_days >= 0)`
   - `payment_terms` `VARCHAR(120) NULL` (e.g., `Net 30`)
   - `warranty_terms` `VARCHAR(200) NULL`
   - `notes` `TEXT NULL`
   - `is_recommended_by_claude` `BOOLEAN NOT NULL DEFAULT FALSE`
   - `created_at`, `updated_at` `TIMESTAMPTZ`

5. **`quote_line_items`**
   - `id` `UUID PK`
   - `vendor_quote_id` `UUID FK -> vendor_quotes.id ON DELETE CASCADE NOT NULL`
   - `description` `VARCHAR(300) NOT NULL`
   - `quantity` `NUMERIC(12, 3) NOT NULL CHECK (quantity > 0)`
   - `unit_price_cents` `BIGINT NOT NULL CHECK (unit_price_cents >= 0)`
   - `line_total_cents` `BIGINT NOT NULL CHECK (line_total_cents >= 0)`

6. **`purchase_orders`**
   - `id` `UUID PK`
   - `po_number` `VARCHAR(40) UNIQUE NOT NULL` (e.g., `PO-2026-0001`)
   - `purchase_request_id` `UUID UNIQUE FK -> purchase_requests.id NOT NULL` *(UNIQUE enforces 1 PO per PR — prevents duplicate POs!)*
   - `vendor_quote_id` `UUID FK -> vendor_quotes.id NOT NULL`
   - `department_id` `UUID FK -> departments.id NOT NULL`
   - `vendor_name` `VARCHAR(180) NOT NULL`
   - `currency` `CHAR(3) NOT NULL DEFAULT 'USD'`
   - `total_cents` `BIGINT NOT NULL CHECK (total_cents >= 0)`
   - `status` `VARCHAR(20) NOT NULL DEFAULT 'ISSUED' CHECK (status IN ('ISSUED', 'CANCELLED'))`
   - `issued_by_id` `UUID FK -> users.id NOT NULL`
   - `issued_at` `TIMESTAMPTZ NOT NULL`

7. **`audit_logs`**
   - `id` `UUID PK`
   - `entity_type` `VARCHAR(50) NOT NULL` (`purchase_request`, `vendor_quote`, `department`, `purchase_order`, `auth`)
   - `entity_id` `UUID NOT NULL`
   - `action` `VARCHAR(60) NOT NULL` (e.g., `PR_CREATED_VIA_MCP`, `PR_UPDATED`, `QUOTE_SELECTED`, `PR_APPROVED`, `PR_REJECTED`, `PO_GENERATED`, `BUDGET_UPDATED`)
   - `actor_type` `VARCHAR(20) NOT NULL CHECK (actor_type IN ('USER', 'MCP_CLIENT', 'SYSTEM'))`
   - `actor_id` `UUID NULL`
   - `actor_label` `VARCHAR(150) NOT NULL` (e.g., `Claude MCP Connector` or `Priya Nair (Manager)`)
   - `details_json` `JSONB NOT NULL DEFAULT '{}'::jsonb`
   - `created_at` `TIMESTAMPTZ NOT NULL DEFAULT NOW()`

8. **`mcp_oauth_clients` / `mcp_tokens` (conditional on OAuth 2.1 implementation)**
   - Optional lightweight tables if SpendPilot acts as a minimal self-hosted OAuth 2.1 Authorization Server for Claude custom connectors, storing registered client IDs, hashed authorization codes (with PKCE `code_challenge`), and hashed opaque access tokens.

---

## 3. REST API Endpoints (`/api/v1`)

| Method | Path | Auth | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/health` | Public | Liveness & DB readiness check |
| `POST` | `/api/v1/auth/login` | Public | Authenticate user, return JWT access token |
| `GET` | `/api/v1/auth/me` | User | Current authenticated user profile |
| `GET` | `/api/v1/dashboard/summary` | User | KPI totals, spend by department, status breakdown, recent activity |
| `GET` | `/api/v1/departments` | User | List departments with `total`, `spent`, and `available` budgets |
| `POST` | `/api/v1/departments` | Admin | Create a department budget |
| `PATCH` | `/api/v1/departments/{id}` | Admin | Update department total budget (cannot drop below `spent`) |
| `GET` | `/api/v1/purchase-requests` | User | List PRs with filtering (`status`, `department_id`, `source`, `q`) |
| `POST` | `/api/v1/purchase-requests` | User | Create a new PR manually via Web UI |
| `GET` | `/api/v1/purchase-requests/{id}` | User | Get full PR detail including vendor quotes, line items, budget check, PO |
| `PATCH` | `/api/v1/purchase-requests/{id}` | Manager/Admin/Owner | Edit DRAFT/PENDING PR fields & select preferred vendor quote |
| `POST` | `/api/v1/purchase-requests/{id}/submit` | User | Move `DRAFT` → `PENDING_APPROVAL` |
| `POST` | `/api/v1/purchase-requests/{id}/approve` | Manager/Admin | Transaction-safe approval + budget deduction + PO creation |
| `POST` | `/api/v1/purchase-requests/{id}/reject` | Manager/Admin | Reject PR with mandatory `rejection_reason` |
| `POST` | `/api/v1/purchase-requests/{id}/quotes` | User | Add a vendor quote to an editable PR |
| `PATCH` | `/api/v1/quotes/{quote_id}` | User | Edit an existing vendor quote on an editable PR |
| `GET` | `/api/v1/purchase-orders` | User | List generated purchase orders |
| `GET` | `/api/v1/purchase-orders/{id}` | User | Purchase order JSON detail |
| `GET` | `/api/v1/purchase-orders/{id}/pdf` | User | Stream downloadable ReportLab PO PDF |
| `GET` | `/api/v1/audit-logs` | User | Paginated, filterable audit trail |
| `GET` | `/api/v1/mcp-info` | User | Connection instructions & endpoint URL (no raw secrets) |

---

## 4. MCP Tools & Schemas (FastMCP at `/mcp`)

**Design principle:** Claude can read budgets, create/update **draft** purchase requests, and add vendor quotes. **Claude CANNOT approve, reject, modify department budgets, or issue purchase orders.** Those actions are strictly human-only via the authenticated Web UI / REST API.

1. **`list_departments()`**
   - *Input:* none
   - *Output:* `{ departments: [{ id, code, name, currency, total_budget, spent_budget, available_budget, fiscal_period }] }`

2. **`check_department_budget(department_code: str, amount: str, currency: str = "USD")`**
   - *Input:* `department_code`, decimal string `amount` (e.g. `"4250.00"`), `currency`
   - *Output:* `{ department_code, currency, requested_amount, available_budget, sufficient: bool, remaining_after_purchase, utilization_percent }`

3. **`create_purchase_request(title, department_code, category, description, quotes, currency="USD", ai_summary_notes=None)`**
   - *Input:*
     - `title: str`
     - `department_code: str`
     - `category: str`
     - `description: str`
     - `currency: str = "USD"`
     - `ai_summary_notes: Optional[str]`
     - `quotes: list[{ vendor_name, vendor_email?, quote_reference?, subtotal, tax?, total, delivery_days?, payment_terms?, warranty_terms?, notes?, is_recommended?, line_items?: [{ description, quantity, unit_price, line_total }] }]`
   - *Validation:* Server recomputes totals from line items or subtotal+tax using `Decimal` → integer cents; rejects mismatches or negative amounts; always forces `status = "DRAFT"` and `source = "MCP_CLAUDE"`.
   - *Output:* `{ id, request_number, status: "DRAFT", estimated_amount, currency, budget_check: { sufficient, available_budget }, quotes_saved: int, review_url }`

4. **`list_purchase_requests(status: Optional[str] = None, department_code: Optional[str] = None, limit: int = 20)`**
   - *Output:* `{ requests: [{ id, request_number, title, department_code, status, source, estimated_amount, currency, quote_count, created_at }] }`

5. **`get_purchase_request(request_number: str)`**
   - *Output:* Full PR detail with vendor quotes, line items, live budget check, and PO number if already approved.

6. **`add_vendor_quote(request_number: str, vendor_name: str, subtotal: str, tax: str = "0.00", total: Optional[str] = None, ...)`**
   - *Guardrail:* Only allowed if PR is in `DRAFT` or `PENDING_APPROVAL` status.
   - *Output:* Saved quote summary + updated budget check.

---

## 5. Deterministic Budget Validation & Approval Rules

1. **Integer Minor Units:** Store all amounts as `BIGINT` minor units (`amount_cents`). Parse external numeric strings via `Decimal` and convert with `ROUND_HALF_UP` only when strictly at 2 decimal places (reject >2 decimals for USD).
2. **Draft Creation Allows Over-Budget (With Warning):** Claude may submit a `DRAFT` PR even if it exceeds the department's available budget, so finance managers can review it and negotiate or adjust the budget. `budget_check.sufficient` will return `false`.
3. **Approval Strictly Enforces Budget:** `POST /api/v1/purchase-requests/{id}/approve` runs inside a single PostgreSQL transaction:
   - Acquires a row-level lock on `purchase_requests` (`SELECT ... FOR UPDATE`).
   - Verifies status is `DRAFT` or `PENDING_APPROVAL`. If already `APPROVED`, returns `409 Conflict` (prevents duplicate approvals & double deductions).
   - Verifies a `selected_quote_id` exists (or accepts one in the approval payload, verifying it belongs to this PR).
   - Acquires a row-level lock on `departments` (`SELECT ... FOR UPDATE`).
   - Checks `total_budget_cents - spent_budget_cents >= selected_quote.total_cents`. If insufficient, rolls back and returns `422 Unprocessable Entity` with exact shortfall.
   - Atomically updates `departments.spent_budget_cents += selected_quote.total_cents`.
   - Sets `purchase_requests.status = 'APPROVED'`, `approved_amount_cents`, `approved_by_id`, `approved_at`.
   - Creates `purchase_orders` row (`purchase_request_id` has a `UNIQUE` constraint as a DB-level safety net against duplicate POs).
   - Appends `PR_APPROVED` and `PO_GENERATED` rows to `audit_logs`.
   - Commits transaction.
4. **Human-Only Approval Guardrail:** No MCP tool invokes `approve_purchase_request`, `reject_purchase_request`, or `update_department_budget`.
5. **Rejection:** Requires a non-empty `rejection_reason`, never touches `spent_budget_cents`, only allowed from `DRAFT` or `PENDING_APPROVAL`, and logs `PR_REJECTED`.

---

## 6. Authentication & Authorization Strategy

### Web App & REST API
- **JWT Bearer Tokens** (signed with HS256 using `JWT_SECRET_KEY`, short expiry e.g. 24h for demo).
- Passwords hashed with **Argon2id** (or `bcrypt`).
- Role-based access control (RBAC):
  - `ADMIN`: Manage budgets, users, approve/reject, view everything.
  - `MANAGER`: Edit PRs, select vendors, approve/reject, view POs & audit logs.
  - `REQUESTER`: Create/edit own draft PRs, view dashboards.
  - `VIEWER`: Read-only access.
- Demo credentials are fictional and seeded by script (not hardcoded in source logic).

### Remote MCP Server (`/mcp`) — Claude Custom Connector Compatibility
- **Verified (from current public Anthropic/MCP documentation & guides):**
  - Claude custom connectors support **remote MCP servers over Streamable HTTP** (`https://<host>/mcp`).
  - Claude supports **OAuth 2.1 with PKCE (`S256`)**, Protected Resource Metadata discovery (**RFC 9728**), Authorization Server Metadata (**RFC 8414**), and Dynamic Client Registration (**RFC 7591**).
  - Callback redirect URIs commonly documented for Claude web connectors include `https://claude.ai/api/mcp/auth_callback` and `https://claude.com/api/mcp/auth_callback`.
  - Claude also supports **no-auth** (public/test) or **custom request headers** (e.g., `Authorization: Bearer <TOKEN>`) on supported configurations.
  - Custom connector auth settings are generally immutable after saving — changing auth mode requires removing and re-adding the connector.
- **Unverified (cannot be confirmed without testing in your live Claude account):**
  - Whether **your specific Claude plan/UI** (Free vs Pro/Team) exposes the custom `Request Headers` bearer-token field alongside OAuth 2.1 in the "Add custom connector" dialog.
  - Exact behavior of Render's free-tier cold start timeout against Claude's MCP discovery/handshake timeout on the first request.
  - Exact FastMCP SDK version behavior with Python 3.14 on Windows vs Linux (Render).
- **Recommended Dual-Path Strategy for the 24-Hour Deadline:**
  1. **Early Connectivity Spike (Phase 3):** Deploy a minimal `/mcp` endpoint with FastMCP Streamable HTTP (`stateless_http=True`) on Render first and test connecting from your Claude account.
  2. Support `Authorization: Bearer <MCP_BEARER_TOKEN>` verification in middleware (simple, secure, fails closed when configured) **and** evaluate whether your Claude UI accepts Bearer header auth directly or requires OAuth 2.1 discovery endpoints (`/.well-known/oauth-protected-resource`, `/.well-known/oauth-authorization-server`, `/oauth/register`, `/oauth/authorize`, `/oauth/token`). If OAuth 2.1 is required by your Claude UI, add a minimal PKCE + DCR adapter in FastAPI before Phase 8.

---

## 7. Deployment Strategy (Render + Supabase)

- **Database:** Supabase PostgreSQL free tier. Use the **Session pooler** or direct IPv4-compatible connection string (`DATABASE_URL`) with SSL (`sslmode=require`).
- **Web Service:** Render Web Service (free tier), **Python 3.12** pinned via `PYTHON_VERSION=3.12.8` (avoids Python 3.14 wheel issues on Linux).
- **Build Command (Phase 7):** Build React frontend (`npm ci && npm run build` inside `frontend/`), copy or serve `frontend/dist/` from FastAPI, install Python dependencies (`pip install -r backend/requirements.txt`).
- **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT` (from `backend/`).
- **Health Check Path:** `/api/v1/health`.
- **Cold Start Note:** Render free tier sleeps after inactivity. Warm the service URL right before running Claude MCP demos or submitting.
