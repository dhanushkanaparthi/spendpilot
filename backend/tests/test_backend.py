from __future__ import annotations

import concurrent.futures
import uuid
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.core.money import decimal_to_minor_units
from app.models import AuditLog, Department, PurchaseOrder, PurchaseRequest
from app.services import procurement_service
from tests.conftest import auth_header


def _create_laptop_pr(client, headers, eng_id: str):
    payload = {
        "title": "Laptop Procurement Test",
        "category": "Hardware",
        "department_id": eng_id,
        "currency": "INR",
        "description": "10 developer laptops",
        "recommendation_notes": "Vendor B is lowest cost at INR 4,95,000.",
        "quotes": [
            {
                "vendor_name": "Vendor A",
                "vendor_email": "a@vendor.demo",
                "delivery_days": 10,
                "payment_terms": "Net 15",
                "tax": "81000.00",
                "line_items": [
                    {"description": "Laptop A", "quantity": "10", "unit_price": "45000.00"},
                    {"description": "Logistics", "quantity": "1", "unit_price": "9000.00"},
                ],
            },
            {
                "vendor_name": "Vendor B",
                "vendor_email": "b@vendor.demo",
                "delivery_days": 7,
                "payment_terms": "Net 30",
                "warranty_terms": "3 Years Onsite",
                "is_recommended_externally": True,
                "tax": "72000.00",
                "line_items": [
                    {"description": "Laptop B", "quantity": "10", "unit_price": "40000.00"},
                    {"description": "Accessories", "quantity": "10", "unit_price": "2300.00"},
                ],
            },
            {
                "vendor_name": "Vendor C",
                "vendor_email": "c@vendor.demo",
                "delivery_days": 5,
                "payment_terms": "50% Advance",
                "tax": "76500.00",
                "line_items": [
                    {"description": "Laptop C", "quantity": "10", "unit_price": "42500.00"},
                    {"description": "Warranty Upgrade", "quantity": "10", "unit_price": "1850.00"},
                ],
            },
        ],
    }
    resp = client.post("/api/v1/purchase-requests", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


# 1. Authentication & Authorization
def test_successful_authentication(client, seeded_env):
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": seeded_env["manager"].email, "password": seeded_env["passwords"]["manager"]},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "access_token" in body
    assert "password_hash" not in body["user"]
    assert body["user"]["role"] == "MANAGER"

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == seeded_env["manager"].email


def test_invalid_authentication(client, seeded_env):
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": seeded_env["manager"].email, "password": "wrong-password"},
    )
    assert resp.status_code == 401


def test_unauthorized_api_access(client):
    assert client.get("/api/v1/departments").status_code == 401
    assert client.get("/api/v1/purchase-requests").status_code == 401
    assert client.get("/api/v1/purchase-orders").status_code == 401
    assert client.get("/api/v1/audit-logs").status_code == 401


# 2. PR & Quote Creation, Calculations, Editing, Selection
def test_pr_creation_and_server_quote_calculations(client, seeded_env):
    req_h = auth_header(client, seeded_env["requester"].email, seeded_env["passwords"]["requester"])
    pr = _create_laptop_pr(client, req_h, str(seeded_env["eng"].id))

    assert pr["status"] == "DRAFT"
    assert pr["currency"] == "INR"
    assert len(pr["quotes"]) == 3
    totals = sorted(q["total"] for q in pr["quotes"])
    assert totals == ["495000.00", "520000.00", "540000.00"]
    # Estimated defaults to lowest quote total
    assert pr["estimated_amount"] == "495000.00"
    assert pr["budget_check"]["sufficient"] is True


def test_negative_prices_and_invalid_quantities_rejected(client, seeded_env):
    req_h = auth_header(client, seeded_env["requester"].email, seeded_env["passwords"]["requester"])
    bad_payload = {
        "title": "Bad Quote PR",
        "category": "Hardware",
        "department_id": str(seeded_env["eng"].id),
        "currency": "INR",
        "quotes": [
            {
                "vendor_name": "Bad Vendor",
                "tax": "0.00",
                "line_items": [{"description": "Item", "quantity": "-2", "unit_price": "100.00"}],
            }
        ],
    }
    assert client.post("/api/v1/purchase-requests", json=bad_payload, headers=req_h).status_code == 422

    bad_payload["quotes"][0]["line_items"] = [{"description": "Item", "quantity": "1", "unit_price": "-50.00"}]
    assert client.post("/api/v1/purchase-requests", json=bad_payload, headers=req_h).status_code == 422

    bad_payload["quotes"][0]["line_items"] = [{"description": "Item", "quantity": "1", "unit_price": 12.34}]
    assert client.post("/api/v1/purchase-requests", json=bad_payload, headers=req_h).status_code == 422


def test_pr_editing_and_vendor_selection(client, seeded_env):
    req_h = auth_header(client, seeded_env["requester"].email, seeded_env["passwords"]["requester"])
    pr = _create_laptop_pr(client, req_h, str(seeded_env["eng"].id))
    vendor_b = next(q for q in pr["quotes"] if q["vendor_name"] == "Vendor B")

    upd = client.patch(
        f"/api/v1/purchase-requests/{pr['id']}",
        json={"title": "Laptop Refresh Updated", "selected_quote_id": vendor_b["id"]},
        headers=req_h,
    )
    assert upd.status_code == 200, upd.text
    assert upd.json()["title"] == "Laptop Refresh Updated"
    assert upd.json()["selected_quote_id"] == vendor_b["id"]

    # Reject selecting a non-existent / foreign quote id
    bad_sel = client.patch(
        f"/api/v1/purchase-requests/{pr['id']}",
        json={"selected_quote_id": str(uuid.uuid4())},
        headers=req_h,
    )
    assert bad_sel.status_code == 422


# 3. Full Approval Workflow, Budget Deduction, PO & PDF, Audit Trail
def test_full_approval_workflow_budget_po_pdf_and_audit(client, seeded_env, db_session_factory):
    req_h = auth_header(client, seeded_env["requester"].email, seeded_env["passwords"]["requester"])
    mgr_h = auth_header(client, seeded_env["manager"].email, seeded_env["passwords"]["manager"])

    pr = _create_laptop_pr(client, req_h, str(seeded_env["eng"].id))
    vendor_b = next(q for q in pr["quotes"] if q["vendor_name"] == "Vendor B")

    # Select Vendor B & submit
    client.patch(
        f"/api/v1/purchase-requests/{pr['id']}",
        json={"selected_quote_id": vendor_b["id"]},
        headers=req_h,
    )
    sub = client.post(f"/api/v1/purchase-requests/{pr['id']}/submit", headers=req_h)
    assert sub.status_code == 200
    assert sub.json()["status"] == "PENDING_APPROVAL"

    # Requester cannot approve
    forbid = client.post(f"/api/v1/purchase-requests/{pr['id']}/approve", json={}, headers=req_h)
    assert forbid.status_code == 403

    # Manager approves
    app_resp = client.post(f"/api/v1/purchase-requests/{pr['id']}/approve", json={}, headers=mgr_h)
    assert app_resp.status_code == 200, app_resp.text
    approved = app_resp.json()
    assert approved["status"] == "APPROVED"
    assert approved["approved_amount"] == "495000.00"
    assert approved["purchase_order"] is not None
    po_id = approved["purchase_order"]["id"]

    # Budget deduction accuracy: 6,00,000 - 4,95,000 = 1,05,000
    depts = client.get("/api/v1/departments", headers=mgr_h).json()
    eng = next(d for d in depts if d["code"] == "ENG")
    assert eng["spent_budget"] == "495000.00"
    assert eng["available_budget"] == "105000.00"

    # Approved PR cannot be edited
    edit_after = client.patch(
        f"/api/v1/purchase-requests/{pr['id']}",
        json={"title": "Tampered"},
        headers=mgr_h,
    )
    assert edit_after.status_code == 409

    # Duplicate approval prevented
    dup = client.post(f"/api/v1/purchase-requests/{pr['id']}/approve", json={}, headers=mgr_h)
    assert dup.status_code == 409

    # Verify PO PDF downloads cleanly and starts with %PDF
    pdf_resp = client.get(f"/api/v1/purchase-orders/{po_id}/pdf", headers=mgr_h)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF")
    assert len(pdf_resp.content) > 1500

    # Audit logs recorded
    logs = client.get(f"/api/v1/audit-logs?entity_id={pr['id']}", headers=mgr_h).json()
    actions = {l["action"] for l in logs}
    assert {"PR_CREATED", "QUOTE_SELECTED", "PR_SUBMITTED", "PR_APPROVED"}.issubset(actions)

    # DB persistence check via fresh session
    with db_session_factory() as db:
        po_count = db.scalar(select(func.count()).select_from(PurchaseOrder))
        assert po_count == 1
        po_audit = db.scalar(
            select(func.count()).select_from(AuditLog).where(AuditLog.action == "PO_GENERATED")
        )
        assert po_audit == 1


# 4. Rejection & Invalid State Transitions
def test_rejection_does_not_deduct_budget(client, seeded_env):
    req_h = auth_header(client, seeded_env["requester"].email, seeded_env["passwords"]["requester"])
    mgr_h = auth_header(client, seeded_env["manager"].email, seeded_env["passwords"]["manager"])

    pr = _create_laptop_pr(client, req_h, str(seeded_env["eng"].id))
    vendor_a = next(q for q in pr["quotes"] if q["vendor_name"] == "Vendor A")
    client.patch(f"/api/v1/purchase-requests/{pr['id']}", json={"selected_quote_id": vendor_a["id"]}, headers=req_h)

    # Cannot approve directly from DRAFT
    assert client.post(f"/api/v1/purchase-requests/{pr['id']}/approve", json={}, headers=mgr_h).status_code == 409

    client.post(f"/api/v1/purchase-requests/{pr['id']}/submit", headers=req_h)
    rej = client.post(
        f"/api/v1/purchase-requests/{pr['id']}/reject",
        json={"rejection_reason": "Please renegotiate lower warranty pricing."},
        headers=mgr_h,
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "REJECTED"

    # Budget untouched
    eng = next(d for d in client.get("/api/v1/departments", headers=mgr_h).json() if d["code"] == "ENG")
    assert eng["spent_budget"] == "0.00"


# 5. Insufficient Budget Prevention
def test_insufficient_budget_blocks_approval(client, seeded_env):
    req_h = auth_header(client, seeded_env["requester"].email, seeded_env["passwords"]["requester"])
    mgr_h = auth_header(client, seeded_env["manager"].email, seeded_env["passwords"]["manager"])

    # Marketing has INR 3,00,000; try approving INR 4,95,000
    pr = _create_laptop_pr(client, req_h, str(seeded_env["mkt"].id))
    vendor_b = next(q for q in pr["quotes"] if q["vendor_name"] == "Vendor B")
    client.patch(f"/api/v1/purchase-requests/{pr['id']}", json={"selected_quote_id": vendor_b["id"]}, headers=req_h)
    client.post(f"/api/v1/purchase-requests/{pr['id']}/submit", headers=req_h)

    resp = client.post(f"/api/v1/purchase-requests/{pr['id']}/approve", json={}, headers=mgr_h)
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "INSUFFICIENT_BUDGET"

    # Verify rollback: Marketing spent remains 0, no PO created
    mkt = next(d for d in client.get("/api/v1/departments", headers=mgr_h).json() if d["code"] == "MKT")
    assert mkt["spent_budget"] == "0.00"
    assert client.get("/api/v1/purchase-orders", headers=mgr_h).json() == []


# 6. PostgreSQL Concurrent Approval Protection (Real row-level locking!)
def test_concurrent_approval_prevents_double_deduction(client, seeded_env, db_session_factory):
    req_h = auth_header(client, seeded_env["requester"].email, seeded_env["passwords"]["requester"])
    pr = _create_laptop_pr(client, req_h, str(seeded_env["eng"].id))
    vendor_b = next(q for q in pr["quotes"] if q["vendor_name"] == "Vendor B")
    client.patch(f"/api/v1/purchase-requests/{pr['id']}", json={"selected_quote_id": vendor_b["id"]}, headers=req_h)
    client.post(f"/api/v1/purchase-requests/{pr['id']}/submit", headers=req_h)

    pr_uuid = uuid.UUID(pr["id"])
    manager_id = seeded_env["manager"].id

    def _attempt_approve():
        with db_session_factory() as db:
            mgr = db.get(type(seeded_env["manager"]), manager_id)
            try:
                procurement_service.approve_purchase_request(db, pr_uuid, mgr)
                return "APPROVED"
            except Exception as exc:
                return f"ERROR:{type(exc).__name__}"

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: _attempt_approve(), range(2)))

    assert results.count("APPROVED") == 1, f"Unexpected concurrent results: {results}"
    assert sum(1 for r in results if r.startswith("ERROR:")) == 1

    with db_session_factory() as db:
        eng = db.get(Department, seeded_env["eng"].id)
        assert eng.spent_budget_minor == decimal_to_minor_units(Decimal("495000.00"))
        assert db.scalar(select(func.count()).select_from(PurchaseOrder)) == 1
        assert db.get(PurchaseRequest, pr_uuid).status == "APPROVED"


# 7. Quote Editing & Adding Quotes
def test_add_and_edit_vendor_quote(client, seeded_env):
    req_h = auth_header(client, seeded_env["requester"].email, seeded_env["passwords"]["requester"])
    pr = _create_laptop_pr(client, req_h, str(seeded_env["eng"].id))

    added = client.post(
        f"/api/v1/purchase-requests/{pr['id']}/quotes",
        json={"vendor_name": "Vendor D", "subtotal": "480000.00", "tax": "0.00", "delivery_days": 14},
        headers=req_h,
    )
    assert added.status_code == 201
    q_id = added.json()["id"]
    assert added.json()["total"] == "480000.00"

    edited = client.patch(
        f"/api/v1/quotes/{q_id}",
        json={"subtotal": "470000.00", "tax": "10000.00"},
        headers=req_h,
    )
    assert edited.status_code == 200
    assert edited.json()["total"] == "480000.00"
    assert edited.json()["tax"] == "10000.00"


# 8. Dashboard Summary Endpoint
def test_dashboard_summary(client, seeded_env):
    req_h = auth_header(client, seeded_env["requester"].email, seeded_env["passwords"]["requester"])
    _create_laptop_pr(client, req_h, str(seeded_env["eng"].id))

    resp = client.get("/api/v1/dashboard/summary", headers=req_h)
    assert resp.status_code == 200
    data = resp.json()
    assert data["currency"] == "INR"
    assert data["total_budget"] == "900000.00"
    assert data["total_requests"] == 1
    assert data["draft_requests"] == 1
