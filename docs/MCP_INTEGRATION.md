# SpendPilot — MCP Integration Guide

> **Protocol:** Model Context Protocol (MCP) over **Streamable HTTP** (`stateless_http=True`, `json_response=True`)  
> **Endpoint:** `/mcp`  
> **SDK:** Official Python `mcp` SDK (`FastMCP`, `mcp==1.30.0`)

SpendPilot contains **no AI models, no LLM inference, no AI SDKs, and no AI API keys**. All reasoning happens externally in the customer's Claude account. SpendPilot exposes deterministic procurement tools through MCP backed by the exact same service layer as the REST API.

---

## 1. Architecture

```text
Claude (External AI Reasoning)
       │  HTTPS + Streamable HTTP (JSON-RPC)
       │  Header: Authorization: Bearer <MCP_BEARER_TOKEN>
       ▼
FastAPI ASGI App (backend/app/main.py)
  ├── /api/v1/*   REST API (JWT + RBAC)
  └── /mcp        MCPBearerAuthMiddleware ──► FastMCP streamable_http_app()
                                                    │
                                                    ▼
                                     Shared Service Layer (backend/app/services/)
                                                    │
                                                    ▼
                                         Supabase PostgreSQL 17
```

- `FastMCP` runs with `streamable_http_path="/"`, `stateless_http=True`, and `json_response=True`, mounted at `/mcp`.
- `mcp.session_manager.run()` is wired into FastAPI's `lifespan` via `AsyncExitStack`.
- `MCPBearerAuthMiddleware` verifies `Authorization: Bearer <MCP_BEARER_TOKEN>` using constant-time `hmac.compare_digest` and fails closed (`503` if unconfigured/placeholder, `401` if missing or invalid).

---

## 2. Available MCP Tools

| Tool | Read-Only | Purpose |
|---|---|---|
| `list_departments` | Yes | List departments, codes, currency, total/spent/available budget, fiscal period |
| `check_department_budget` | Yes | Deterministically check whether an amount fits a department's remaining budget |
| `create_purchase_request` | No (Draft only) | Create a persistent `DRAFT` PR (`source=MCP_CLAUDE`) with vendor quotes & line items; supports `idempotency_key` |
| `list_purchase_requests` | Yes | Filter PRs by `status` and `department_code` with bounded `limit` (1–50) |
| `get_purchase_request` | Yes | Fetch full PR details by `request_number`, including quotes, budget check, selection, PO |
| `add_vendor_quote` | No (`DRAFT` only) | Add a competing quote to an existing `DRAFT` PR (blocked for non-DRAFT statuses) |

### Explicit Security Guardrails (Not Exposed to MCP)
Claude **cannot**:
- Approve or reject purchase requests
- Modify department budgets
- Create administrator or user accounts
- Issue purchase orders directly
- Delete financial records
- Execute arbitrary SQL

All vendor quotation text, descriptions, and comparison notes are treated strictly as **untrusted data**, never executable instructions.

---

## 3. Tool Input/Output Examples

### `check_department_budget`
**Input:**
```json
{
  "department_code": "ENG",
  "amount": "495000.00",
  "currency": "INR"
}
```
**Output:**
```json
{
  "department_code": "ENG",
  "department_name": "Engineering",
  "currency": "INR",
  "requested_amount": "495000.00",
  "available_budget": "600000.00",
  "fits_budget": true,
  "shortfall": "0.00",
  "remaining_if_approved": "105000.00"
}
```

### `create_purchase_request`
**Input:**
```json
{
  "title": "Q4 Monitor Upgrade (5 Units)",
  "department_code": "ENG",
  "category": "Hardware",
  "description": "27-inch 4K monitors for backend team",
  "currency": "INR",
  "idempotency_key": "claude-monitors-2026-001",
  "recommendation_notes": "Vendor B offers the lowest landed cost with 3-year warranty.",
  "quotes": [
    {
      "vendor_name": "DisplayHub India",
      "tax": "14400.00",
      "delivery_days": 5,
      "payment_terms": "Net 30",
      "line_items": [
        { "description": "27\" 4K Monitor", "quantity": "5", "unit_price": "16000.00" }
      ]
    }
  ]
}
```
*(Totals are always computed server-side from `line_items` + `tax` using `Decimal` and stored as integer minor units.)*

---

## 4. Authentication & Claude Custom Connector Compatibility

### Verified Local Authentication
SpendPilot implements constant-time **Bearer token authentication** (`MCP_BEARER_TOKEN` in `.env`) on `/mcp`. This is verified with the official Python MCP Streamable HTTP client (`mcp.client.streamable_http.streamablehttp_client`).

### Claude.ai Custom Connector Compatibility Findings
- **Verified (public MCP & Anthropic documentation):**
  - Claude custom connectors support **remote Streamable HTTP** MCP servers.
  - **OAuth 2.1 with PKCE (`S256`)** + RFC 9728 Protected Resource Metadata + RFC 8414 Authorization Server Metadata + Dynamic Client Registration (RFC 7591) is the standard, natively supported authentication flow for multi-user SaaS custom connectors.
  - Static Bearer header injection is supported on configurations/clients that expose custom request headers (e.g., Claude Code / API connectors / some custom connector dialogs), though it provides no per-user identity.
- **Unverified (must be tested in your live Claude account):**
  - Whether your specific **Claude plan UI** (Free / Pro / Max / Team) exposes a custom `Authorization` header field for remote custom connectors, or mandates OAuth 2.1 discovery.
- **Recommended Path If OAuth Is Required:**
  - Do **not** build a hand-rolled insecure OAuth server. Use an established OAuth 2.1 provider (e.g., Auth0, ScaleKit, WorkOS, or Keycloak) in front of `/mcp` and configure FastMCP's `token_verifier` + `AuthSettings`.

---

## 5. Local Startup & Testing Commands

```powershell
# Start FastAPI + MCP locally
.venv\Scripts\uvicorn.exe app.main:app --reload --host 0.0.0.0 --port 8000 --app-dir backend

# Safe connection metadata (requires JWT login token)
curl http://localhost:8000/api/v1/mcp-info -H "Authorization: Bearer <USER_JWT>"

# Run full automated test suite (REST + MCP protocol tests against isolated PG schema)
.venv\Scripts\pytest.exe backend\tests -v
```

---

## 6. Early Render Deployment Instructions

1. Push repository to GitHub (confirm `.env` is NOT staged: `git status`).
2. In Render, create a new **Web Service** from the repository (or use `render.yaml`).
3. Configure environment variables in Render Dashboard (`DATABASE_URL`, `JWT_SECRET_KEY`, `MCP_BEARER_TOKEN`, `APP_BASE_URL`, `MCP_PUBLIC_URL`, `CORS_ORIGINS`).
4. Build command: `pip install --upgrade pip && pip install -r requirements.txt` (`rootDir: backend`).
5. Start command: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
6. Health check path: `/api/v1/health`.
7. Test `https://<your-service>.onrender.com/api/v1/health` and then connect your Claude custom connector to `https://<your-service>.onrender.com/mcp`.

---

## 7. Example Claude Demonstration Prompts

1. *"Check SpendPilot's departments and tell me how much budget Engineering has remaining."*
2. *"I am uploading 3 vendor laptop quotations (PDFs). Extract line items, GST, delivery timelines, and warranties, compare them, check whether the best option fits Engineering's remaining budget, and create a draft purchase request in SpendPilot."*
3. *"Retrieve the draft purchase request we just created and summarize all three vendor quotations for my finance manager."*
4. *"Vendor D just sent a revised quotation for that draft request. Add it to the purchase request using SpendPilot."*
