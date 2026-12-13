# SpendPilot — Architecture & Diagrams

SpendPilot uses a clean, deterministic, shared-service-layer architecture backed by Supabase PostgreSQL 17. All AI reasoning occurs externally in the customer's Claude account.

---

## 1. Overall System Architecture

```mermaid
flowchart TB
    subgraph External["External User Environment"]
        Claude["Customer Claude Account\n(PDF reading, extraction, reasoning)"]
        Browser["Finance Team Browser\n(React 18 + TypeScript + Vite)"]
    end

    subgraph FrontendHost["Frontend Hosting (Render Static / Vercel)"]
        SPA["SpendPilot Web App\n9 Pages · Tailwind CSS · Recharts · TanStack Query"]
    end

    subgraph Render["Render Web Service (Python 3.12 · FastAPI ASGI)"]
        PathFix["MCPPathNormalizerMiddleware\n(/mcp → /mcp/ without HTTP 307)"]
        MCPAuth["MCPBearerAuthMiddleware\n(Constant-Time Bearer Auth + Fail-Closed)"]
        MCP["FastMCP Streamable HTTP (/mcp)\n6 Tools (4 Read-Only, 2 Draft Write)"]
        REST["FastAPI REST API (/api/v1/*)\nJWT HS256 + Argon2id + RBAC"]
        Services["Shared Service Layer\n(Decimal / Integer Minor-Unit Math)"]
        PDF["ReportLab PO PDF Generator"]
    end

    subgraph Supabase["Supabase PostgreSQL 17 (SSL)"]
        DB[("7 Core Tables\nCHECK + UNIQUE Constraints\nSELECT ... FOR UPDATE Locks")]
    end

    Claude -->|"HTTPS Streamable HTTP\nAuthorization: Bearer"| PathFix
    PathFix --> MCPAuth --> MCP --> Services
    Browser --> SPA
    SPA -->|"HTTPS JSON + JWT Bearer"| REST --> Services
    REST --> PDF
    Services -->|"SQLAlchemy 2.x (psycopg3)"| DB
```

---

## 2. Claude MCP Communication Flow

```mermaid
sequenceDiagram
    participant U as User (Finance / Ops)
    participant C as Claude Account
    participant M as SpendPilot /mcp
    participant S as Shared Service Layer
    participant DB as Supabase PostgreSQL

    U->>C: Upload vendor quotation PDFs & ask to draft PR
    C->>M: POST /mcp (initialize, Bearer token)
    M-->>C: 200 OK (protocolVersion, SpendPilot MCP)
    C->>M: POST /mcp (tools/list)
    M-->>C: 6 tools (no approve/reject/budget/PO tools)

    C->>M: tools/call list_departments()
    M->>S: department_service.list_departments()
    S->>DB: SELECT * FROM departments
    DB-->>S: ENG ₹6,00,000 · MKT ₹3,00,000 · OPS ₹4,00,000 · HR ₹2,00,000
    S-->>C: Department budgets JSON

    C->>M: tools/call check_department_budget(ENG, "247800.00", "INR")
    S-->>C: fits_budget: true, remaining_if_approved: "352200.00"

    C->>M: tools/call create_purchase_request(quotes, idempotency_key)
    M->>S: procurement_service.create_purchase_request()
    Note over S: Forces source=MCP_CLAUDE, status=DRAFT<br/>Computes totals server-side in integer minor units
    S->>DB: INSERT PR + quotes + line_items + PR_CREATED_VIA_MCP audit log
    DB-->>S: Committed (PR-2026-0003)
    S-->>C: Draft PR summary + budget_check + review_url
```

---

## 3. Purchase Request & Human Approval Workflow

```mermaid
stateDiagram-v2
    [*] --> DRAFT : Created via Claude MCP\nor Web UI
    DRAFT --> DRAFT : Edit details, add/edit quotes,\nselect preferred vendor (human)
    DRAFT --> PENDING_APPROVAL : Submit for Approval\n(requires >= 1 quote & selected vendor)
    PENDING_APPROVAL --> PENDING_APPROVAL : Manager reviews quotes &\nbudget validation
    PENDING_APPROVAL --> APPROVED : Manager / Admin approves\n(transaction-safe budget deduction + PO)
    PENDING_APPROVAL --> REJECTED : Manager / Admin rejects\n(mandatory reason, no budget deducted)
    APPROVED --> [*] : Immutable financial record\nPO PDF downloadable
    REJECTED --> [*] : Closed (no budget impact)
```

---

## 4. Deterministic Budget Validation & Purchase Order Generation

```mermaid
flowchart TD
    Start["POST /api/v1/purchase-requests/{id}/approve\n(Manager or Admin JWT)"] --> Tx["BEGIN PostgreSQL Transaction"]
    Tx --> LockPR["SELECT * FROM purchase_requests\nWHERE id = :id FOR UPDATE"]
    LockPR --> CheckStatus{"status == PENDING_APPROVAL?"}
    CheckStatus -- No --> Conflict["ROLLBACK → 409 Conflict\n(Prevents duplicate approval)"]
    CheckStatus -- Yes --> CheckQuote{"selected_quote belongs to PR?"}
    CheckQuote -- No --> ValErr["ROLLBACK → 422 Validation Error"]
    CheckQuote -- Yes --> LockDept["SELECT * FROM departments\nWHERE id = :dept_id FOR UPDATE"]
    LockDept --> CheckBudget{"total - spent >= quote.total?"}
    CheckBudget -- No --> Insuff["ROLLBACK → 422 INSUFFICIENT_BUDGET\n(Exact shortfall returned)"]
    CheckBudget -- Yes --> Deduct["UPDATE departments\nSET spent_budget_minor += quote.total_minor"]
    Deduct --> ApprovePR["UPDATE purchase_requests\nSET status = 'APPROVED',\napproved_amount_minor = quote.total_minor"]
    ApprovePR --> CreatePO["INSERT INTO purchase_orders\n(UNIQUE purchase_request_id)"]
    CreatePO --> Audit["INSERT INTO audit_logs\n(PR_APPROVED + PO_GENERATED)"]
    Audit --> Commit["COMMIT → 200 OK\nDownloadable ReportLab PO PDF ready"]
```
