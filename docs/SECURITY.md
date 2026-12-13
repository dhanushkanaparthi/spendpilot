# SpendPilot — Security Model & Controls

SpendPilot is engineered around **deterministic server-side financial controls** and **strict human-in-the-loop authorization**.

---

## 1. Zero AI Inside SpendPilot
- No OpenAI, Anthropic, or Gemini API keys exist in SpendPilot.
- No AI SDKs, LLM inference engines, or vector databases are installed.
- All external vendor text, descriptions, and Claude comparison notes are stored and displayed strictly as **untrusted data**, never executable instructions.

---

## 2. Human-in-the-Loop Guardrails (MCP Restrictions)
The remote MCP server exposes **6 tools only**:
- **Read-only (4):** `list_departments`, `check_department_budget`, `list_purchase_requests`, `get_purchase_request`
- **Draft write (2):** `create_purchase_request`, `add_vendor_quote`

MCP **cannot**:
- Approve or reject purchase requests
- Modify department budgets
- Create or modify user/admin accounts
- Issue purchase orders directly
- Delete financial records
- Modify `PENDING_APPROVAL`, `APPROVED`, `REJECTED`, or `CANCELLED` requests
- Execute arbitrary SQL

`create_purchase_request` always forces `source = "MCP_CLAUDE"` and `status = "DRAFT"` server-side regardless of caller input.

---

## 3. Authentication & Authorization
- **Web App / REST API:**
  - Password hashing: **Argon2id** (`argon2-cffi`).
  - Session tokens: **JWT (`HS256`)** signed with `JWT_SECRET_KEY`, requiring `sub`, `role`, and `exp`.
  - Role-Based Access Control (RBAC):
    - `ADMIN`: manage departments/budgets, create/edit PRs, approve/reject, view all records.
    - `MANAGER`: create/edit PRs, select vendors, approve/reject, view POs & audit logs.
    - `REQUESTER`: create/edit draft PRs, add quotes, submit for approval.
    - `VIEWER`: read-only access.
  - API responses never return `password_hash`.
- **Remote MCP Server (`/mcp`):**
  - Enforced by `MCPBearerAuthMiddleware` using constant-time **`hmac.compare_digest`**.
  - **Fails closed:** returns `503 Service Unavailable` if `MCP_BEARER_TOKEN` is missing, too short, or a placeholder; returns `401 Unauthorized` with `WWW-Authenticate` on missing/invalid tokens.
  - **DNS Rebinding Protection:** enabled (`TransportSecuritySettings(enable_dns_rebinding_protection=True)`) with explicit `allowed_hosts` derived from `APP_BASE_URL`, `MCP_PUBLIC_URL`, optional `MCP_ALLOWED_HOSTS`, and localhost.

---

## 4. Financial Integrity & Concurrency Safety
- **Exact money math:** Stored as PostgreSQL `BIGINT` minor units (`*_minor`), validated using Python `Decimal`. Raw JSON floats are explicitly rejected via `mode="before"` Pydantic validators (`422`).
- **Server-side calculation:** Line totals, subtotals, and grand totals are always computed on the server.
- **Database constraints:** `CHECK (spent_budget_minor <= total_budget_minor)`, `CHECK (total_minor = subtotal_minor + tax_minor)`, `CHECK (quantity > 0)`, non-negativity checks, and `UNIQUE (purchase_request_id)` on `purchase_orders`.
- **Transaction safety:** Approvals acquire PostgreSQL row-level locks (`SELECT ... FOR UPDATE`) on both `purchase_requests` and `departments` inside one atomic transaction. Concurrent approval attempts result in exactly **1 approval, 1 PO, and 1 budget deduction** (verified with multi-threaded PostgreSQL tests).
- **Idempotency protection:** Reusing an `idempotency_key` with an identical payload returns the existing PR safely; reusing it with a **different** payload returns **`409 Conflict`**.
- **Record locking:** Approved and rejected requests cannot be edited (`409 Conflict`).

---

## 5. Secrets & Repository Hygiene
- `.env` is excluded by `.gitignore` and verified absent from tracked files and Git commit history.
- `.env.example` and `frontend/.env.example` contain placeholders only.
- Frontend reads only `VITE_API_BASE_URL`; zero backend credentials or MCP tokens are bundled into client JavaScript.
- `GET /api/v1/mcp-info` exposes safe metadata only and never returns raw tokens.
- CORS uses explicit configured origins (`CORS_ORIGINS`).

---

## 6. Known Security Trade-Offs (MVP Scope)
- **Static MCP Bearer token:** Appropriate for single-tenant demo/evaluation. Multi-tenant SaaS production deployments should place an established OAuth 2.1 provider (e.g., Auth0, ScaleKit, WorkOS) in front of `/mcp`.
- **Browser token storage:** JWT is stored in `localStorage` for cross-origin SPA simplicity; production hardening should migrate to `HttpOnly; Secure; SameSite` cookies.
