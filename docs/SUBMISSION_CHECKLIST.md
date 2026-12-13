# SpendPilot — Submission Checklist

Use this checklist before sharing the repository and live URLs for the Volopay Product & Tech hiring assignment.

## Security & Hygiene
- [x] `.env` is excluded by `.gitignore` and NOT tracked in Git
- [x] Zero secrets found in tracked files or Git commit history
- [x] `.env.example` and `frontend/.env.example` contain placeholders only
- [x] Zero AI models, LLM inference, AI SDKs, or AI API keys inside SpendPilot
- [x] MCP exposes 6 tools only (4 read-only, 2 draft-only write; zero approval/delete/budget/SQL tools)
- [x] MCP Bearer authentication fails closed (`401` / `503`) with constant-time comparison
- [x] DNS rebinding protection enabled with explicit `allowed_hosts`

## Functionality & Live Verification
- [x] Supabase PostgreSQL 17 connected via SSL Session Pooler
- [x] Alembic migrations `0001_initial_schema` and `0002_pr_idempotency_key` applied
- [x] Render backend & remote MCP server live at `https://spendpilot-api.onrender.com`
- [x] `/mcp` and `/mcp/` both work without HTTP `307` redirects
- [x] Live Claude custom connector connected & verified across all 6 MCP tools
- [x] End-to-end workflow verified on `PR-2026-0003` (MCP draft → quote comparison → manual vendor select → submit → approve → PO PDF → budget deduction → audit log)
- [x] Status-aware post-approval `BudgetValidationCard` fixed & covered by 5 regression tests

## Automated Quality Checks
- [x] Backend + MCP pytest suite executed against isolated temporary PostgreSQL schema (`docs/TEST_RESULTS.md`)
- [x] Frontend `typecheck` (`tsc --noEmit`) passed
- [x] Frontend `lint` (`eslint src --max-warnings 0`) passed
- [x] Frontend `test` (`vitest run`) passed
- [x] Frontend `build` (`tsc -b && vite build`) passed

## Live Deployment URLs (Verified `200 OK`)
- **Frontend:** https://spendpilot-k2ko.onrender.com
- **Backend API:** https://spendpilot-api.onrender.com
- **Health Check:** https://spendpilot-api.onrender.com/api/v1/health
- **MCP Endpoint:** `https://spendpilot-api.onrender.com/mcp`

## What to Send in the Volopay Submission Form (PDF Page 3)
1. **Your video:** Unlisted/public link, **5 minutes or less** (use [DEMO_SCRIPT.md](./DEMO_SCRIPT.md): `45s` + `30s` + `60s` + `120s` + `45s`).
2. **Your live app:** `https://spendpilot-k2ko.onrender.com` + **dedicated test login** (share `manager@spendpilot.demo` and its password privately in the form — never commit passwords to GitHub).
3. **Your MCP link:** `https://spendpilot-api.onrender.com/mcp` + simple Claude connection steps ([MCP_INTEGRATION.md](./MCP_INTEGRATION.md)) + your `MCP_BEARER_TOKEN` shared privately in the form.

## Manual Steps Remaining Before Final Submission
- [x] Deploy `frontend/` to Render Static Site (`https://spendpilot-k2ko.onrender.com`)
- [x] Replace frontend URL placeholder in `README.md` with verified URL
- [x] Verify both live frontend and backend health endpoint return `200 OK`
- [ ] Record 3–5 minute demo video following [docs/DEMO_SCRIPT.md](./DEMO_SCRIPT.md)
- [ ] Warm `https://spendpilot-api.onrender.com/api/v1/health` right before submitting/demoing (Render free tier cold start)
