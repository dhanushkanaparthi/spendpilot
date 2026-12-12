from __future__ import annotations

import asyncio
import secrets
import uuid
from contextlib import asynccontextmanager
from decimal import Decimal

import httpx
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from sqlalchemy import func, select

from app.core.money import decimal_to_minor_units
from app.main import create_app
from app.mcp_server.server import MCP_TOOL_NAMES, set_mcp_session_factory_override
from app.models import AuditLog, Department, PurchaseOrder, PurchaseRequest
from tests.conftest import auth_header


def _run_with_mcp_client(db_session_factory, token: str, coro_fn):
    """Run an async MCP client coroutine against the real ASGI FastAPI + /mcp mount via uvicorn."""
    import socket
    import threading
    import time
    import uvicorn

    set_mcp_session_factory_override(db_session_factory)
    app = create_app(use_fresh_mcp=True)

    # Override REST DB dependency as well for cross-interface consistency checks
    from app.core.database import get_db

    def _override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db

    # Pick an ephemeral free localhost port
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    mcp_url = f"{base_url}/mcp/"

    try:
        with httpx.Client(trust_env=False, timeout=5.0) as hc:
            for _ in range(40):
                try:
                    if hc.get(f"{base_url}/api/v1/health").status_code == 200:
                        break
                except Exception:
                    time.sleep(0.1)

        async def _runner():
            headers = {"Authorization": f"Bearer {token}"}
            async with streamablehttp_client(
                mcp_url,
                headers=headers,
                httpx_client_factory=lambda **kw: httpx.AsyncClient(trust_env=False, **kw),
            ) as (read_stream, write_stream, _):
                async with ClientSession(read_stream, write_stream) as session:
                    init_result = await session.initialize()
                    return await coro_fn(session, init_result, base_url)

        return asyncio.run(_runner())
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        app.dependency_overrides.clear()
        set_mcp_session_factory_override(None)


def _extract_json(call_result):
    import json

    assert not call_result.isError, f"Tool call returned error: {call_result}"
    if call_result.structuredContent is not None:
        sc = call_result.structuredContent
        if isinstance(sc, dict) and list(sc.keys()) == ["result"] and isinstance(sc["result"], dict):
            return sc["result"]
        return sc
    return json.loads(call_result.content[0].text)


def test_mcp_auth_rejects_missing_and_invalid_tokens(db_session_factory, seeded_env):
    import socket
    import threading
    import time
    import uvicorn

    from app.core.config import get_settings

    settings = get_settings()
    app = create_app(use_fresh_mcp=True)

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()

    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        with httpx.Client(trust_env=False, timeout=5.0) as hc:
            for _ in range(40):
                try:
                    if hc.get(f"http://127.0.0.1:{port}/").status_code == 200:
                        break
                except Exception:
                    time.sleep(0.1)

            # Missing Authorization header on BOTH /mcp and /mcp/ (no 307 redirect!)
            for path in ("/mcp", "/mcp/"):
                r_missing = hc.post(
                    f"http://127.0.0.1:{port}{path}",
                    json={"jsonrpc": "2.0", "id": 1, "method": "initialize"},
                    follow_redirects=False,
                )
                assert r_missing.status_code == 401, f"{path} returned {r_missing.status_code}"
                assert "location" not in {k.lower() for k in r_missing.headers.keys()}
                assert "www-authenticate" in {k.lower() for k in r_missing.headers.keys()}

            # Invalid token on BOTH /mcp and /mcp/ (no 307 redirect!)
            for path in ("/mcp", "/mcp/"):
                r_bad = hc.post(
                    f"http://127.0.0.1:{port}{path}",
                    headers={"Authorization": f"Bearer invalid-{secrets.token_hex(8)}"},
                    json={"jsonrpc": "2.0", "id": 1, "method": "initialize"},
                    follow_redirects=False,
                )
                assert r_bad.status_code == 401, f"{path} returned {r_bad.status_code}"
                assert settings.MCP_BEARER_TOKEN not in r_bad.text

            # Valid token initialize on /mcp (no trailing slash, no 307 redirect!)
            init_payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "regression-test", "version": "1.0"},
                },
            }
            r_ok = hc.post(
                f"http://127.0.0.1:{port}/mcp",
                headers={
                    "Authorization": f"Bearer {settings.MCP_BEARER_TOKEN}",
                    "Accept": "application/json, text/event-stream",
                },
                json=init_payload,
                follow_redirects=False,
            )
            assert r_ok.status_code == 200, f"/mcp returned {r_ok.status_code}: {r_ok.text}"
            assert "location" not in {k.lower() for k in r_ok.headers.keys()}
            assert r_ok.json()["result"]["serverInfo"]["name"] == "SpendPilot Procurement MCP"
    finally:
        server.should_exit = True
        thread.join(timeout=5)


def test_mcp_info_endpoint_exposes_no_secrets(client, seeded_env):
    from app.core.config import get_settings

    settings = get_settings()
    headers = auth_header(client, seeded_env["requester"].email, seeded_env["passwords"]["requester"])
    resp = client.get("/api/v1/mcp-info", headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["transport"] == "streamable-http"
    assert set(body["tools"]) == set(MCP_TOOL_NAMES)
    assert settings.MCP_BEARER_TOKEN not in resp.text


def test_mcp_auth_fails_closed_when_token_unconfigured():
    import asyncio
    from app.mcp_server.auth import MCPBearerAuthMiddleware

    called = False

    async def dummy_app(scope, receive, send):
        nonlocal called
        called = True

    events = []

    async def fake_send(msg):
        events.append(msg)

    async def _run():
        mw = MCPBearerAuthMiddleware(dummy_app, token_provider=lambda: "REPLACE_WITH_TOKEN")
        await mw({"type": "http", "headers": []}, None, fake_send)

    asyncio.run(_run())
    assert called is False
    assert events[0]["status"] == 503


def test_root_html_landing_page_and_health_without_frontend(client):
    html_resp = client.get("/", headers={"Accept": "text/html"})
    assert html_resp.status_code == 200
    assert "SpendPilot" in html_resp.text
    assert "text/html" in html_resp.headers["content-type"]

    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["service"] == "SpendPilot"


def test_mcp_end_to_end_protocol_persistence_and_guardrails(db_session_factory, seeded_env):
    from app.core.config import get_settings

    token = get_settings().MCP_BEARER_TOKEN

    async def _scenario(session: ClientSession, init_result, base_url: str):
        # 1. Handshake & Tool discovery
        assert init_result.serverInfo.name == "SpendPilot Procurement MCP"
        tools_resp = await session.list_tools()
        discovered = {t.name for t in tools_resp.tools}
        assert discovered == set(MCP_TOOL_NAMES)

        # Guardrail: no forbidden tools exist
        forbidden = {
            "approve_purchase_request",
            "reject_purchase_request",
            "update_department_budget",
            "delete_purchase_request",
            "issue_purchase_order",
            "execute_sql",
        }
        assert discovered.isdisjoint(forbidden)

        # 2. List departments
        depts = _extract_json(await session.call_tool("list_departments", {}))
        assert depts["count"] == 2
        eng = next(d for d in depts["departments"] if d["code"] == "ENG")
        assert eng["available_budget"] == "600000.00"
        assert eng["currency"] == "INR"

        # 3. Check department budget (read-only)
        chk = _extract_json(
            await session.call_tool(
                "check_department_budget",
                {"department_code": "ENG", "amount": "495000.00", "currency": "INR"},
            )
        )
        assert chk["fits_budget"] is True
        assert chk["remaining_if_approved"] == "105000.00"

        # Over-budget check
        chk_over = _extract_json(
            await session.call_tool(
                "check_department_budget",
                {"department_code": "MKT", "amount": "495000.00", "currency": "INR"},
            )
        )
        assert chk_over["fits_budget"] is False
        assert chk_over["shortfall"] == "195000.00"

        # 4. Create purchase request with 3 competing vendor quotes + idempotency key
        idem_key = f"mcp-e2e-{uuid.uuid4().hex[:10]}"
        create_args = {
            "title": "MCP Cloud Server Rack Procurement",
            "department_code": "ENG",
            "category": "Hardware",
            "description": "Created via official MCP Python client test",
            "currency": "INR",
            "idempotency_key": idem_key,
            "recommendation_notes": "Vendor B offers best total cost and 3-yr warranty.",
            "quotes": [
                {
                    "vendor_name": "Vendor A",
                    "tax": "81000.00",
                    "delivery_days": 10,
                    "payment_terms": "Net 15",
                    "line_items": [
                        {"description": "Server Unit A", "quantity": "10", "unit_price": "45000.00"},
                        {"description": "Setup", "quantity": "1", "unit_price": "9000.00"},
                    ],
                },
                {
                    "vendor_name": "Vendor B",
                    "tax": "72000.00",
                    "delivery_days": 7,
                    "payment_terms": "Net 30",
                    "warranty_terms": "3 Years Onsite",
                    "is_recommended_externally": True,
                    "line_items": [
                        {"description": "Server Unit B", "quantity": "10", "unit_price": "40000.00"},
                        {"description": "Cables & Rails", "quantity": "10", "unit_price": "2300.00"},
                    ],
                },
                {
                    "vendor_name": "Vendor C",
                    "tax": "76500.00",
                    "delivery_days": 5,
                    "payment_terms": "50% Advance",
                    "line_items": [
                        {"description": "Server Unit C", "quantity": "10", "unit_price": "42500.00"},
                        {"description": "Warranty Pack", "quantity": "10", "unit_price": "1850.00"},
                    ],
                },
            ],
        }
        created = _extract_json(await session.call_tool("create_purchase_request", create_args))
        assert created["source"] == "MCP_CLAUDE"
        assert created["status"] == "DRAFT"
        assert created["currency"] == "INR"
        assert len(created["quotes"]) == 3
        assert created["estimated_amount"] == "495000.00"
        pr_number = created["request_number"]
        pr_id = created["id"]

        # 5. Idempotency check: repeating same key returns same PR without duplicating
        dup_created = _extract_json(await session.call_tool("create_purchase_request", create_args))
        assert dup_created["request_number"] == pr_number
        assert dup_created["id"] == pr_id

        # 5b. Reusing same idempotency_key with different payload must fail (no silent wrong PR)
        mismatched_args = dict(create_args)
        mismatched_args["title"] = "Completely Different Purchase Request"
        mismatch_resp = _extract_json(await session.call_tool("create_purchase_request", mismatched_args))
        assert "error" in mismatch_resp
        assert "Idempotency key" in mismatch_resp["error"]

        # 6. Invalid quotation rejected cleanly
        bad_q = _extract_json(
            await session.call_tool(
                "add_vendor_quote",
                {
                    "request_number": pr_number,
                    "quote": {
                        "vendor_name": "Bad Vendor",
                        "tax": "0.00",
                        "line_items": [{"description": "Bad Item", "quantity": "-1", "unit_price": "100.00"}],
                    },
                },
            )
        )
        assert "error" in bad_q

        # 7. Add 4th valid quote via MCP
        added_q = _extract_json(
            await session.call_tool(
                "add_vendor_quote",
                {
                    "request_number": pr_number,
                    "quote": {
                        "vendor_name": "Vendor D",
                        "subtotal": "480000.00",
                        "tax": "0.00",
                        "delivery_days": 14,
                    },
                },
            )
        )
        assert added_q["total_quotes"] == 4
        assert added_q["quote"]["total"] == "480000.00"

        # 8. List & Retrieve PR via MCP
        listed = _extract_json(
            await session.call_tool("list_purchase_requests", {"status": "DRAFT", "department_code": "ENG"})
        )
        assert any(r["request_number"] == pr_number for r in listed["purchase_requests"])

        fetched = _extract_json(await session.call_tool("get_purchase_request", {"request_number": pr_number}))
        assert fetched["request_number"] == pr_number
        assert len(fetched["quotes"]) == 4

        # 9. Cross-verify REST API sees exact same persistent record, edit via REST, approve via REST
        async with httpx.AsyncClient(trust_env=False, base_url=base_url, timeout=10.0) as hc:
            login = await hc.post(
                "/api/v1/auth/login",
                json={"email": seeded_env["manager"].email, "password": seeded_env["passwords"]["manager"]},
            )
            assert login.status_code == 200
            mgr_h = {"Authorization": f"Bearer {login.json()['access_token']}"}

            rest_pr = (await hc.get(f"/api/v1/purchase-requests/{pr_id}", headers=mgr_h)).json()
            assert rest_pr["request_number"] == pr_number
            assert rest_pr["source"] == "MCP_CLAUDE"
            assert len(rest_pr["quotes"]) == 4

            vendor_b = next(q for q in rest_pr["quotes"] if q["vendor_name"] == "Vendor B")
            upd = await hc.patch(
                f"/api/v1/purchase-requests/{pr_id}",
                json={"title": "MCP Rack Procurement (Reviewed)", "selected_quote_id": vendor_b["id"]},
                headers=mgr_h,
            )
            assert upd.status_code == 200

            # Confirm MCP reads the updated title & selected vendor
            after_edit = _extract_json(await session.call_tool("get_purchase_request", {"request_number": pr_number}))
            assert after_edit["title"] == "MCP Rack Procurement (Reviewed)"
            assert after_edit["selected_vendor_name"] == "Vendor B"

            # Submit & approve via human REST API
            assert (await hc.post(f"/api/v1/purchase-requests/{pr_id}/submit", headers=mgr_h)).status_code == 200
            app_resp = await hc.post(f"/api/v1/purchase-requests/{pr_id}/approve", json={}, headers=mgr_h)
            assert app_resp.status_code == 200

            # Confirm MCP cannot modify approved request
            blocked = _extract_json(
                await session.call_tool(
                    "add_vendor_quote",
                    {
                        "request_number": pr_number,
                        "quote": {"vendor_name": "Late Vendor", "subtotal": "1000.00", "tax": "0.00"},
                    },
                )
            )
            assert "error" in blocked

        return pr_id

    pr_id_str = _run_with_mcp_client(db_session_factory, token, _scenario)

    # 10. Persistence & Audit verification in a completely fresh DB session after server shutdown
    with db_session_factory() as db:
        pr = db.get(PurchaseRequest, uuid.UUID(pr_id_str))
        assert pr is not None
        assert pr.status == "APPROVED"
        assert pr.source == "MCP_CLAUDE"
        assert db.scalar(select(func.count()).select_from(PurchaseOrder)) == 1
        eng = db.get(Department, seeded_env["eng"].id)
        assert eng.spent_budget_minor == decimal_to_minor_units(Decimal("495000.00"))
        mcp_logs = list(
            db.scalars(
                select(AuditLog).where(
                    AuditLog.entity_id == pr.id,
                    AuditLog.actor_type == "MCP_CLIENT",
                )
            ).all()
        )
        actions = {l.action for l in mcp_logs}
        assert "PR_CREATED_VIA_MCP" in actions
        assert "QUOTE_ADDED" in actions
