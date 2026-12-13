# SpendPilot — Automated & Live Verification Results

All results below were executed directly against the repository on **2026-12-13** without fabricating or skipping checks.

---

## 1. Summary

| Suite | Command | Result | Duration |
|---|---|---|---|
| **Backend & MCP (PostgreSQL 17)** | `.venv\Scripts\pytest.exe backend\tests -v --tb=short` | **17 passed, 0 failed, 0 skipped** (2 minor warnings) | `180.03s` |
| **Frontend Type Check** | `npm run typecheck` (`tsc --noEmit`) | **PASS (0 errors)** | — |
| **Frontend Lint** | `npm run lint` (`eslint src --max-warnings 0`) | **PASS (0 errors, 0 warnings)** | — |
| **Frontend Unit Tests** | `npm test` (`vitest run`) | **11 passed, 0 failed** (`2` test files) | `12.44s` |
| **Frontend Production Build** | `npm run build` (`tsc -b && vite build`) | **PASS** (`2060` modules) | `10.21s` |
| **Repository Security Audit** | Automated scan of `96` tracked files & `git log -p` | **PASS (0 secret hits)** | — |

---

## 2. Backend & MCP Automated Tests (17/17 Passed)

Executed inside an isolated temporary PostgreSQL schema (`spendpilot_test_*`, dropped automatically on teardown) on Supabase PostgreSQL 17 so real row-level locks, `CHECK` constraints, `UNIQUE` constraints, and JSONB columns were exercised without touching demonstration data.

1. `test_successful_authentication` — **PASSED**
2. `test_invalid_authentication` — **PASSED**
3. `test_unauthorized_api_access` — **PASSED**
4. `test_pr_creation_and_server_quote_calculations` — **PASSED**
5. `test_negative_prices_and_invalid_quantities_rejected` — **PASSED** (including raw JSON float rejection via `mode="before"` validators)
6. `test_pr_editing_and_vendor_selection` — **PASSED**
7. `test_full_approval_workflow_budget_po_pdf_and_audit` — **PASSED** (approve, deduct, PO created, PDF `%PDF` bytes verified, edit/duplicate blocked with `409`, audit trail complete)
8. `test_rejection_does_not_deduct_budget` — **PASSED**
9. `test_insufficient_budget_blocks_approval` — **PASSED** (`422 INSUFFICIENT_BUDGET` + full rollback)
10. `test_concurrent_approval_prevents_double_deduction` — **PASSED** (two threads racing `SELECT ... FOR UPDATE` → 1 approval, 1 PO, 1 deduction)
11. `test_add_and_edit_vendor_quote` — **PASSED**
12. `test_dashboard_summary` — **PASSED**
13. `test_mcp_auth_rejects_missing_and_invalid_tokens` — **PASSED** (both `/mcp` and `/mcp/` return `401` with `WWW-Authenticate` and zero `307` redirects; valid `/mcp` returns `200`)
14. `test_mcp_info_endpoint_exposes_no_secrets` — **PASSED**
15. `test_mcp_auth_fails_closed_when_token_unconfigured` — **PASSED** (`503`)
16. `test_root_html_landing_page_and_health_without_frontend` — **PASSED**
17. `test_mcp_end_to_end_protocol_persistence_and_guardrails` — **PASSED** (official MCP Python client handshake, 6-tool discovery, zero forbidden tools, idempotency retry & mismatch `409` protection, REST↔MCP consistency, post-approval MCP mutation blocked, fresh-session persistence, `MCP_CLIENT` audit logs)

*Harmless warnings:* `starlette.testclient` `httpx` deprecation warning and `streamablehttp_client` alias deprecation warning.

---

## 3. Frontend Automated Tests (11/11 Passed)

- **`src/test/budgetPanel.test.tsx` (5 tests — 141ms):**
  - `APPROVED`: displays final approved amount (`₹2,47,800.00`) and live remaining budget (`₹3,52,200.00`) without double subtraction (`₹1,04,400.00` absent) or prospective badges
  - `DRAFT`: displays prospective available, proposed, and projected remaining budget
  - `PENDING_APPROVAL`: displays prospective validation check
  - Over-budget `PENDING_APPROVAL`: displays `Insufficient Budget` badge and shortfall
  - `REJECTED`: displays `No Budget Deducted` badge and explanatory note
- **`src/test/app.test.tsx` (6 tests — 161ms):**
  - Indian lakh currency formatting (`₹6,00,000.00`, `₹2,47,800.00`, `₹17,700.00`)
  - Null/empty formatting fallback
  - Percentage and status label formatting
  - Status & source badge rendering (`Claude MCP` vs `Web UI`)
  - Unauthenticated redirect to `/login`
  - Server error alert rendering on invalid credentials

### Production Build Artifacts
- `dist/index.html` (`0.91 kB` │ gzip `0.51 kB`)
- `dist/assets/index-DrEqMGVw.css` (`22.36 kB` │ gzip `4.80 kB`)
- `dist/assets/index-D6kHFbaL.js` (`766.16 kB` │ gzip `212.92 kB`)

---

## 4. Repository Security Audit

- **Tracked files scanned:** `96`
- **Sensitive files tracked (`.env`, `.pem`, `.key`):** `0`
- **`.env.example` contains placeholders only:** `True`
- **Exact `.env` secret matches in tracked files:** `0`
- **Exact `.env` secret matches in Git history (`git log -p --all`):** `0`
- **Generic API key pattern hits (`sk-`, `sk-ant-`, `AIza`, `AKIA`):** `0`
