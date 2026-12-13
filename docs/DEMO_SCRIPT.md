# SpendPilot — 5-Minute Founder Pitch Script (Volopay Format)

> **Hard limit from Volopay PDF:** **5 minutes maximum** (longer videos will not be watched).
> **Exact timing:** `0:45` + `0:30` + `1:00` + `2:00` + `0:45` = **`5:00`**

---

## 1. Who You Are *(0:00 – 0:45 · 45 seconds)*

**Goal:** Introduce yourself as the founder and share your background.

**Prompt / Script Guide:**
- Hi, I'm **Dhanush**, the founder of **SpendPilot**.
- Share 2–3 concise sentences on your background (education, engineering/product experience, what you like building, and why you're excited about fintech/B2B SaaS).
- *"I built SpendPilot in 24 hours for the Volopay Product & Tech Assignment — a procurement platform that runs on Claude via MCP, with zero AI inside our app."*

*(Personalize with your exact background — keep it tight at ~40–45 seconds.)*

---

## 2. Your Best Work *(0:45 – 1:15 · 30 seconds)*

**Goal:** One thing you did really well, backed by **numbers or proof**.

**Prompt / Script Guide:**
- Name **one** concrete past project, achievement, or internship result.
- State the measurable outcome (users, revenue, latency reduction, accuracy, hackathon win, deployment scale, or SpendPilot proof itself if preferred: e.g., *"`0` AI API keys inside the app, `17/17` PostgreSQL + MCP protocol tests and `11/11` frontend tests passing, live on Render + Supabase with real Claude MCP integration"*).

*(Replace with your strongest real metric — stop at 1:15!)*

---

## 3. Why This Business Will Win *(1:15 – 2:15 · 60 seconds)*

**Goal:** Who is it for? What problem does it solve? **Why do people need SpendPilot, and not just Claude?**

**Talking Points:**
- **Who:** Small and medium businesses (SMBs) — founders, finance managers, and ops teams (10–200 employees).
- **Problem:** Vendor quotes arrive scattered across PDFs, emails, and WhatsApp. Finance teams manually extract line items, compare totals & GST, check department budgets, chase approvals, and issue POs.
- **Why SpendPilot, not just Claude:** Claude can read quotes and compare vendors — **but Claude cannot be your system of record.** Claude doesn't:
  - Enforce department budgets with PostgreSQL row-level locking (`SELECT ... FOR UPDATE`),
  - Keep a persistent multi-user dashboard alive after the chat ends,
  - Separate AI drafting from human-only Manager/Admin approval,
  - Prevent duplicate POs or double budget deductions, or
  - Maintain an immutable audit trail and generate downloadable PO PDFs.
- **The moat / unit economics edge:** Because the customer's own Claude plan pays for all AI reasoning, **SpendPilot pays ₹0 per AI call.**

---

## 4. Live Demo *(2:15 – 4:15 · 2 minutes)*

**Goal:** Type a request in Claude, show it appear in SpendPilot, then **edit it manually** (plus show approval, budget deduction & PO PDF).

**On-screen flow (keep brisk!):**
1. **0:00 – 0:25 | Claude creates a real draft PR via MCP**
   - In Claude (connected to `https://spendpilot-api.onrender.com/mcp`), type:
     > *"Check Engineering's remaining budget in SpendPilot. Compare these two laptop quotes (Dell ₹2,65,500 and HP ₹2,47,800) and create a draft purchase request in SpendPilot."*
   - Show Claude calling `list_departments` / `check_department_budget` / `create_purchase_request`.
2. **0:25 – 0:55 | Show it appear in SpendPilot & edit it manually**
   - Open `https://spendpilot-k2ko.onrender.com` → **Purchase Requests**.
   - Open the new `Claude MCP`-badged draft request.
   - Click **Edit Details** (update title/notes and save) to prove humans can edit Claude-created records permanently.
   - Highlight the **Vendor Quotation Comparison** table (**Lowest Cost** badge + **Potential Savings** — never auto-selected or auto-approved).
3. **0:55 – 1:30 | Submit, Human Approve, Budget Deduction & PO PDF**
   - Manually select the preferred vendor → **Submit for Approval**.
   - Approve as Finance Manager (`Priya Nair`) → confirm in the modal.
   - Point to the **Budget Impact** card (`Budget Deducted`, final approved amount, exact live remaining balance — never double-subtracted).
   - Click **Download PO PDF** and flash the ReportLab A4 PDF.
4. **1:30 – 2:00 | Quick Proof of Guardrails & Persistence**
   - Open **Audit Logs** (`PR_CREATED_VIA_MCP` → `PR_APPROVED` → `PO_GENERATED`).
   - Mention: *"Even after closing Claude, everything lives in Supabase PostgreSQL — and Claude has zero tools to approve, reject, change budgets, or issue POs."*

---

## 5. The Money *(4:15 – 5:00 · 45 seconds)*

**Goal:** Cost per customer · Pricing · First 100 customers · 1-year & 3-year vision.

**Realistic SaaS Economics (adjust numbers to your conviction):**
- **Cost per customer:** ~₹150–₹300/month (~$2–$3.50) amortized hosting + PostgreSQL DB + PDF storage — **₹0 in LLM/AI API costs** (customer's own Claude plan pays for inference).
- **Pricing:** Simple SMB SaaS tiers — **₹4,999/mo** (~$59/mo) Starter (up to 15 users) · **₹12,999/mo** (~$149/mo) Growth (multi-department approvals, custom policies, audit exports). **>90% gross margin.**
- **First 100 customers:** Founder-led outreach to Indian/SEA SMB finance heads & startup CFO communities, CA/bookkeeper referral partners, LinkedIn demos showing *"upload 3 vendor PDFs → approved PO in 60 seconds,"* and a free tier (up to 5 PRs/month) to drive viral word-of-mouth.
- **1-Year Plan:** 100 paying SMBs (~₹6L–₹8L MRR / ~₹75L–₹95L ARR), OAuth 2.1 multi-tenant MCP, Slack/email notifications, Tally/Zoho/ERP export.
- **3-Year Plan:** 1,500+ SMBs across India/SEA/US (~₹10Cr+ ARR), expanding into full procurement-to-pay with corporate card & AP automation — the exact workflow where SpendPilot complements a platform like **Volopay**.

---

### Pre-Recording Checklist
- [ ] Warm backend: open `https://spendpilot-api.onrender.com/api/v1/health` (confirm `200 healthy`).
- [ ] Have two tabs open side-by-side: **Claude** (connected to `/mcp`) and **SpendPilot** (`https://spendpilot-k2ko.onrender.com`).
- [ ] Keep a stopwatch visible so total video length is **≤ 4:55** (safely under the 5:00 hard cutoff).
