# SpendPilot — 3–5 Minute Demonstration Script

**Goal:** Show how an SMB finance team goes from messy vendor quotations in Claude to an approved, budget-verified, auditable Purchase Order PDF in SpendPilot — with zero AI infrastructure inside SpendPilot.

---

### 1. Problem Statement & Hook *(30 sec)*
- *"SMB finance teams get vendor quotes scattered across PDFs, emails, and chats. Comparing them manually, checking budgets, and chasing approvals wastes hours and risks overspending."*
- *"SpendPilot solves this without operating any AI models or LLM API keys. Your own Claude account does the extraction and reasoning; SpendPilot connects over remote MCP as the deterministic financial control plane."*

### 2. SpendPilot Overview Dashboard *(30 sec)*
- Open the **Overview Dashboard**.
- Highlight real-time INR department budgets: Engineering (`₹6,00,000`), Marketing (`₹3,00,000`), Operations (`₹4,00,000`), HR (`₹2,00,000`).
- Show the **Department Budget Utilization** chart, **PR Status** donut chart, and **Recent Procurement Activity**.

### 3. Claude Live Budget Retrieval *(30 sec)*
- Switch to **Claude** (connected to `https://spendpilot-api.onrender.com/mcp`).
- Prompt: *"Check SpendPilot's departments and tell me Engineering's remaining available budget."*
- Show Claude calling `list_departments` and returning the exact live Supabase PostgreSQL balance.

### 4. AI-Assisted Draft Purchase Request Creation *(45 sec)*
- Upload two or three fictional vendor quotation PDFs (e.g., Dell vs HP laptops) into Claude.
- Prompt: *"Extract line items, GST, delivery timelines, and warranty terms from these quotes, compare them, check if the lowest option fits Engineering's budget, and create a draft purchase request in SpendPilot."*
- Show Claude calling `check_department_budget` and `create_purchase_request` (`source=MCP_CLAUDE`, `status=DRAFT`).

### 5. Vendor Quotation Comparison in SpendPilot *(30 sec)*
- Refresh **Purchase Requests** in SpendPilot and open the new `Claude MCP`-badged draft.
- Walk through the **Vendor Quotation Comparison** table:
  - Side-by-side line items, taxes, totals, delivery days, payment & warranty terms.
  - **Lowest Cost** badge and **Potential Savings** banner (e.g., `₹17,700.00` saved).
  - Emphasize: **Lowest quote is highlighted only — never auto-selected or auto-approved.**

### 6. Human Selection, Approval & Budget Deduction *(45 sec)*
- Manually select the preferred vendor, click **Submit for Approval**.
- Switch to the **Approval Center** (logged in as Finance Manager `Priya Nair`).
- Click **Approve** and confirm in the modal.
- Show the status-aware **Budget Impact** panel:
  - **`Budget Deducted`** badge
  - **`Final Approved Amount`** (e.g., `₹2,47,800.00`)
  - **`Current Remaining (ENG)`** (e.g., `₹3,52,200.00` — exact single deduction, never double-subtracted!)

### 7. Purchase Order PDF Download *(20 sec)*
- Click **Download PO PDF** (or open **Purchase Orders**).
- Show the generated **ReportLab A4 PDF** with SpendPilot branding, vendor info, itemized pricing, GST, Indian number grouping, and approval authorization.

### 8. Over-Budget Prevention & AI Permission Restrictions *(30 sec)*
- Ask Claude: *"Approve that purchase request and also try creating a purchase request that exceeds Engineering's remaining budget."*
- Point out:
  - Claude **cannot approve, reject, modify budgets, or issue POs** — those tools do not exist on the MCP server.
  - On any over-budget check, SpendPilot deterministically reports **`fits_budget: false`** and blocks approval server-side (`422 INSUFFICIENT_BUDGET`).

### 9. Immutable Audit Trail & Wrap-Up *(20 sec)*
- Open **Audit Logs**.
- Filter by actor type (`Claude MCP` vs `Web UI User`) to show the complete end-to-end provenance (`PR_CREATED_VIA_MCP` → `QUOTE_SELECTED` → `PR_SUBMITTED` → `PR_APPROVED` → `PO_GENERATED`).
- Close: *"SpendPilot delivers AI-assisted procurement speed with zero AI infrastructure risk and complete financial control."*
