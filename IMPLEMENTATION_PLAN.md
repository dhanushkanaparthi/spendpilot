# SpendPilot — 24-Hour Implementation Plan

This plan prioritizes **one complete, reliable end-to-end workflow** and validates **live Claude MCP connectivity early** before heavy frontend investment.

---

## Time Budget Overview (~16–18 focused hours inside 24h window)

| Phase | Goal | Est. Time | Status |
|---|---|---|---|
| **Phase 1** | Architecture, environment check, docs & scaffold | 0.5h (done) | Done |
| **Phase 2** | Database schema, migrations/init, shared service layer, REST API | 2.5h (done) | Done |
| **Phase 3** | FastMCP Streamable HTTP server + **early Render MCP prep** | 2.0h (done) | Done |
| **Phase 4** | Premium React + Tailwind frontend (fintech light theme) | 3.5h (done) | Done |
| **Phase 4.1** | Live E2E verification + status-aware post-approval budget panel fix | 0.25h (done) | Done |
| **Phase 5** | Frontend ↔ Backend full integration | 1.5h | Pending |
| **Phase 6** | Security hardening & Pytest automated suite | 1.5h | Pending |
| **Phase 7** | GitHub push & full Render + Supabase deployment | 1.0h | Pending |
| **Phase 8** | Live Claude custom connector integration & real quote upload test | 1.0h | Pending |
| **Phase 9** | End-to-end verification (MCP → Review → Edit → Approve → PO PDF → Audit) | 1.0h | Pending |
| **Phase 10** | Submission README, demo script, screenshots, backup buffer | 1.5h | Pending |
| **Total Remaining** | | **~15.5 hours** | |

---

## Detailed Milestones

### Early De-Risking Rule: Deployed MCP Spike (End of Phase 3)
Before building out the full React UI in Phase 4, deploy the minimal backend + `/mcp` endpoint to Render (connected to Supabase) and test connecting it from the target Claude account. This immediately exposes:
- Whether Claude accepts static Bearer header auth or requires full OAuth 2.1 discovery (RFC 9728 / RFC 8414 / DCR / PKCE).
- Whether Render free-tier HTTPS and cold-start latency work smoothly with Claude Streamable HTTP.

### Phase Breakdown

- **Phase 1 (Complete):** Workspace inspection, tool version check, architecture & schema design, MCP compatibility research, directory scaffold, `README.md`, `ARCHITECTURE.md`, `IMPLEMENTATION_PLAN.md`, `.gitignore`, `.env.example`.
- **Phase 2 (Database & Backend):**
  - Set up Python 3.12 virtual environment via `uv` (recommended over Python 3.14 for wheel reliability).
  - Implement SQLAlchemy 2.x models (`users`, `departments`, `purchase_requests`, `vendor_quotes`, `quote_line_items`, `purchase_orders`, `audit_logs`).
  - Implement seed script with fictional SMB data (4 departments, 3 users, sample PRs/quotes).
  - Implement shared deterministic services in `backend/app/services/` with `SELECT ... FOR UPDATE` transactions and integer minor-unit math.
  - Implement FastAPI REST routers + JWT auth + ReportLab PO PDF generator.
- **Phase 3 (MCP Server Integration + Early Deployment Check):**
  - Mount FastMCP (`stateless_http=True, json_response=True`) at `/mcp` with lifespan wiring.
  - Expose 6 tools backed by the shared service layer (no approval tool exposed to Claude).
  - Test locally via HTTP JSON-RPC probe / MCP Inspector.
  - Deploy minimal service to Render and verify live Claude custom connector handshake.
- **Phase 4 (Premium Frontend Development):**
  - Initialize Vite + React + TypeScript + Tailwind CSS.
  - Build original SpendPilot fintech light theme: collapsible sidebar, KPI cards, Recharts spend/budget visualizations, vendor quote comparison table, status badges, PO download view, audit timeline, MCP connection setup guide, and proper loading/empty/error states.
- **Phase 5 (Integration):**
  - Connect all views to `/api/v1/*`, handle JWT auth, edit flows, approve/reject modals, PDF downloads, and live budget shortfall errors.
- **Phase 6 (Security & Testing):**
  - Pytest suite covering: currency precision, budget enforcement, duplicate approval prevention (`409`), over-budget rejection (`422`), concurrent approval safety, MCP tool cannot approve, auth/RBAC checks, PDF generation, and audit trail completeness.
- **Phase 7 (GitHub & Full Deployment):**
  - Push clean repository (no `.env` or secrets).
  - Configure Render build script to compile `frontend/dist` and serve it from FastAPI.
- **Phase 8 (Live Claude MCP Integration):**
  - Upload real/fictional vendor quotation PDFs into Claude, compare vendors, create a real PR via MCP, confirm persistence after ending the Claude conversation.
- **Phase 9 (End-to-End Verification):**
  - Walk the full workflow in the deployed app: view MCP-created PR, edit, select vendor, approve, download PO PDF, verify budget deduction & audit trail.
- **Phase 10 (Documentation & Submission):**
  - Finalize README with live URL, demo login instructions, architecture diagram, and short walkthrough script.

---

## Technical Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| **Python 3.14 wheel incompatibility** (e.g., `psycopg`, `pydantic-core`, `argon2-cffi`, `reportlab`) | Medium | High | Use `uv` locally to create a Python 3.12 venv and pin `PYTHON_VERSION=3.12.8` on Render. |
| **Claude custom connector requires OAuth 2.1 instead of static Bearer header** | Medium | High | Run the early Render MCP connectivity test right after Phase 3; if required, add minimal OAuth 2.1 discovery + PKCE + DCR endpoints before Phase 4/8. |
| **FastMCP mounted on FastAPI fails with task group / lifespan error** | Medium | Medium | Wire `mcp.session_manager.run()` explicitly inside FastAPI's `lifespan` using `AsyncExitStack`, and test `/mcp` initialization immediately. |
| **Render free-tier cold start times out Claude handshake** | Medium | Medium | Pre-warm the Render URL before demos; keep startup lightweight; use `stateless_http=True`. |
| **Duplicate approval / race condition double-deducts budget** | Low | Critical | Enforce PostgreSQL `SELECT ... FOR UPDATE` on PR and department rows, `UNIQUE` constraint on `purchase_orders.purchase_request_id`, and check constraint `spent_budget_cents <= total_budget_cents`. |
| **Supabase free-tier IPv6 vs IPv4 connection issues on Render** | Medium | Medium | Use Supabase's **Session Pooler** IPv4-compatible connection string (`DATABASE_URL`). |
| **24-hour time overrun on frontend polish** | Medium | Medium | Focus on one complete, crisp workflow first; reuse clean Tailwind components rather than custom design systems. |
