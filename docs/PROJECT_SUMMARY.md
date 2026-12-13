# SpendPilot — Project Summary

**Tagline:** Intelligent Procurement. Controlled Spending.  
**Context:** Volopay Product & Tech Hiring Assignment MVP  
**Live Frontend:** https://spendpilot-k2ko.onrender.com  
**Live Backend / MCP:** https://spendpilot-api.onrender.com (`.../mcp`)

---

## Executive Summary

SpendPilot is a Claude-connected procurement, vendor quotation comparison, budget validation, and purchase approval SaaS platform built for small and medium businesses (SMBs).

Unlike typical AI wrappers, **SpendPilot runs zero AI models, zero LLM inference, zero AI SDKs, and zero AI API keys**. All document understanding and reasoning stay inside the customer's own Claude account. SpendPilot acts as the **deterministic system of record and financial control plane** — exposing a secured remote **Model Context Protocol (MCP)** server that lets Claude create structured draft purchase requests while strictly enforcing human-in-the-loop approvals, server-side budget math, transaction safety, Purchase Order PDF generation, and an immutable audit trail.

---

## Business Value

- **Eliminates manual data entry:** Finance teams upload messy vendor quote PDFs or emails to Claude; Claude extracts line items, taxes, delivery timelines, and terms straight into SpendPilot as structured drafts.
- **Prevents overspending deterministically:** Department budgets are validated server-side using exact integer minor units (`BIGINT`) and PostgreSQL row-level locks (`SELECT ... FOR UPDATE`).
- **Maintains human accountability:** AI assists with drafting and comparison notes, but **only authorized human Managers/Admins** can approve purchases, deduct budgets, or issue POs.
- **Audit-ready compliance:** Every MCP action and Web UI decision is logged with actor type (`MCP_CLIENT`, `USER`, `SYSTEM`), actor label, timestamp, and structured JSON details.

---

## Key Milestones Completed

| Phase | Deliverable |
|---|---|
| **Phase 1** | Architecture, PostgreSQL schema design, MCP specs, docs & scaffold |
| **Phase 2** | FastAPI backend, SQLAlchemy 2.x, Alembic migrations, Argon2id + JWT RBAC, shared service layer, ReportLab PO PDF generator, seeded INR departments & laptop scenario |
| **Phase 3** | Official Python `mcp` SDK (`FastMCP`) Streamable HTTP server mounted at `/mcp`, 6 typed/annotated tools, Bearer auth middleware, idempotency key migration |
| **Phase 3.1 & 3.2** | Linux dependency markers (`pywin32`), DNS rebinding explicit host allowlist, idempotency payload mismatch protection (`409`), Render deployment, and `/mcp` HTTP `307` redirect fix verified live with Claude |
| **Phase 4 & 4.1** | Complete 9-page responsive React + TypeScript + Tailwind SaaS frontend, live E2E workflow verification (`PR-2026-0003`: Dell ₹2,65,500 vs HP ₹2,47,800, ₹17,700 savings), and status-aware post-approval `BudgetValidationCard` fix |
| **Final Prep** | Security review, automated test re-run, Mermaid architecture diagrams, demo script, and submission checklist |

---

## Core Metrics of the Implementation

- **7 PostgreSQL tables:** `departments`, `users`, `purchase_requests`, `vendor_quotes`, `quote_line_items`, `purchase_orders`, `audit_logs`
- **20+ REST API endpoints** under `/api/v1/*` with interactive Swagger UI (`/docs`)
- **6 MCP tools:** 4 read-only + 2 draft-only write tools (0 approval/delete/budget-edit/SQL tools)
- **9 Frontend pages:** Login, Overview Dashboard, Departments & Budgets, Purchase Requests, PR Detail & Vendor Comparison, Approval Center, Purchase Orders, Audit Logs, MCP Integration
- **Zero AI SDKs / API keys** inside the SpendPilot codebase
