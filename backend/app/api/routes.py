from __future__ import annotations

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.config import get_settings
from app.core.database import check_db_health, get_db
from app.models.entities import (
    ActorType,
    PurchaseRequestSource,
    User,
    UserRole,
)
from app.schemas.api import (
    ApproveRequestPayload,
    AuditLogResponse,
    DashboardSummaryResponse,
    DepartmentCreate,
    DepartmentResponse,
    DepartmentUpdate,
    LoginRequest,
    PurchaseOrderResponse,
    PurchaseRequestCreate,
    PurchaseRequestDetailResponse,
    PurchaseRequestSummaryResponse,
    PurchaseRequestUpdate,
    RejectRequestPayload,
    TokenResponse,
    UserResponse,
    VendorQuoteCreate,
    VendorQuoteResponse,
    VendorQuoteUpdate,
)
from app.services import (
    audit_service,
    auth_service,
    department_service,
    po_service,
    procurement_service,
)

api_router = APIRouter(prefix="/api/v1")


# ---------------------------------------------------------------------------
# Health & Authentication
# ---------------------------------------------------------------------------

@api_router.get("/health", tags=["Health"])
def health_check():
    db_ok = False
    try:
        db_ok = check_db_health()
    except Exception:
        db_ok = False
    settings = get_settings()
    return {
        "status": "healthy" if db_ok else "degraded",
        "service": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database_connected": db_ok,
        "default_currency": settings.DEFAULT_CURRENCY,
    }


@api_router.post("/auth/login", response_model=TokenResponse, tags=["Authentication"])
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user, token = auth_service.authenticate_user(db, payload.email, payload.password)
    settings = get_settings()
    return TokenResponse(
        access_token=token,
        expires_in=settings.JWT_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(user),
    )


@api_router.get("/auth/me", response_model=UserResponse, tags=["Authentication"])
def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)


# ---------------------------------------------------------------------------
# Dashboard & Departments
# ---------------------------------------------------------------------------

@api_router.get("/dashboard/summary", response_model=DashboardSummaryResponse, tags=["Dashboard"])
def dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return procurement_service.get_dashboard_summary(db)


@api_router.get("/departments", response_model=List[DepartmentResponse], tags=["Departments"])
def list_departments(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return [department_service.serialize_department(d) for d in department_service.list_departments(db)]


@api_router.post(
    "/departments",
    response_model=DepartmentResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Departments"],
)
def create_department(
    payload: DepartmentCreate,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db),
):
    dept = department_service.create_department(db, payload, current_user)
    return department_service.serialize_department(dept)


@api_router.patch("/departments/{department_id}", response_model=DepartmentResponse, tags=["Departments"])
def update_department(
    department_id: uuid.UUID,
    payload: DepartmentUpdate,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db),
):
    dept = department_service.update_department(db, department_id, payload, current_user)
    return department_service.serialize_department(dept)


# ---------------------------------------------------------------------------
# Purchase Requests
# ---------------------------------------------------------------------------

@api_router.get(
    "/purchase-requests",
    response_model=List[PurchaseRequestSummaryResponse],
    tags=["Purchase Requests"],
)
def list_purchase_requests(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    department_id: Optional[uuid.UUID] = Query(default=None),
    source: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prs = procurement_service.list_purchase_requests(
        db,
        status=status_filter,
        department_id=department_id,
        source=source,
        q=q,
        limit=limit,
        offset=offset,
    )
    return [procurement_service.serialize_pr_summary(pr) for pr in prs]


@api_router.post(
    "/purchase-requests",
    response_model=PurchaseRequestDetailResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Purchase Requests"],
)
def create_purchase_request(
    payload: PurchaseRequestCreate,
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.MANAGER, UserRole.REQUESTER])),
    db: Session = Depends(get_db),
):
    pr = procurement_service.create_purchase_request(
        db,
        payload,
        actor_type=ActorType.USER,
        actor_id=current_user.id,
        actor_label=f"{current_user.full_name} ({current_user.role})",
        source=PurchaseRequestSource.WEB_UI,
    )
    return procurement_service.serialize_pr_detail(pr)


@api_router.get(
    "/purchase-requests/{pr_id}",
    response_model=PurchaseRequestDetailResponse,
    tags=["Purchase Requests"],
)
def get_purchase_request(
    pr_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pr = procurement_service.get_purchase_request(db, pr_id)
    return procurement_service.serialize_pr_detail(pr)


@api_router.patch(
    "/purchase-requests/{pr_id}",
    response_model=PurchaseRequestDetailResponse,
    tags=["Purchase Requests"],
)
def update_purchase_request(
    pr_id: uuid.UUID,
    payload: PurchaseRequestUpdate,
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.MANAGER, UserRole.REQUESTER])),
    db: Session = Depends(get_db),
):
    pr = procurement_service.update_purchase_request(db, pr_id, payload, current_user)
    return procurement_service.serialize_pr_detail(pr)


@api_router.post(
    "/purchase-requests/{pr_id}/submit",
    response_model=PurchaseRequestDetailResponse,
    tags=["Purchase Requests"],
)
def submit_purchase_request(
    pr_id: uuid.UUID,
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.MANAGER, UserRole.REQUESTER])),
    db: Session = Depends(get_db),
):
    pr = procurement_service.submit_purchase_request(db, pr_id, current_user)
    return procurement_service.serialize_pr_detail(pr)


@api_router.post(
    "/purchase-requests/{pr_id}/approve",
    response_model=PurchaseRequestDetailResponse,
    tags=["Purchase Requests"],
)
def approve_purchase_request(
    pr_id: uuid.UUID,
    payload: ApproveRequestPayload = ApproveRequestPayload(),
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.MANAGER])),
    db: Session = Depends(get_db),
):
    pr = procurement_service.approve_purchase_request(
        db, pr_id, current_user, selected_quote_id=payload.selected_quote_id
    )
    return procurement_service.serialize_pr_detail(pr)


@api_router.post(
    "/purchase-requests/{pr_id}/reject",
    response_model=PurchaseRequestDetailResponse,
    tags=["Purchase Requests"],
)
def reject_purchase_request(
    pr_id: uuid.UUID,
    payload: RejectRequestPayload,
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.MANAGER])),
    db: Session = Depends(get_db),
):
    pr = procurement_service.reject_purchase_request(db, pr_id, payload.rejection_reason, current_user)
    return procurement_service.serialize_pr_detail(pr)


# ---------------------------------------------------------------------------
# Vendor Quotations
# ---------------------------------------------------------------------------

@api_router.post(
    "/purchase-requests/{pr_id}/quotes",
    response_model=VendorQuoteResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Vendor Quotations"],
)
def add_vendor_quote(
    pr_id: uuid.UUID,
    payload: VendorQuoteCreate,
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.MANAGER, UserRole.REQUESTER])),
    db: Session = Depends(get_db),
):
    quote = procurement_service.add_vendor_quote(
        db,
        pr_id,
        payload,
        actor_type=ActorType.USER,
        actor_id=current_user.id,
        actor_label=f"{current_user.full_name} ({current_user.role})",
    )
    return procurement_service.serialize_quote(quote)


@api_router.patch(
    "/quotes/{quote_id}",
    response_model=VendorQuoteResponse,
    tags=["Vendor Quotations"],
)
def update_vendor_quote(
    quote_id: uuid.UUID,
    payload: VendorQuoteUpdate,
    current_user: User = Depends(require_roles([UserRole.ADMIN, UserRole.MANAGER, UserRole.REQUESTER])),
    db: Session = Depends(get_db),
):
    quote = procurement_service.update_vendor_quote(db, quote_id, payload, current_user)
    return procurement_service.serialize_quote(quote)


# ---------------------------------------------------------------------------
# Purchase Orders
# ---------------------------------------------------------------------------

@api_router.get("/purchase-orders", response_model=List[PurchaseOrderResponse], tags=["Purchase Orders"])
def list_purchase_orders(
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pos = po_service.list_purchase_orders(db, limit=limit, offset=offset)
    return [po_service.serialize_purchase_order(po) for po in pos]


@api_router.get("/purchase-orders/{po_id}", response_model=PurchaseOrderResponse, tags=["Purchase Orders"])
def get_purchase_order(
    po_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    po = po_service.get_purchase_order(db, po_id)
    return po_service.serialize_purchase_order(po)


@api_router.get("/purchase-orders/{po_id}/pdf", tags=["Purchase Orders"])
def download_purchase_order_pdf(
    po_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    po = po_service.get_purchase_order(db, po_id)
    pdf_bytes = po_service.render_po_pdf_bytes(po)
    filename = f"{po.po_number}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ---------------------------------------------------------------------------
# Audit History
# ---------------------------------------------------------------------------

@api_router.get("/audit-logs", response_model=List[AuditLogResponse], tags=["Audit Logs"])
def list_audit_logs(
    entity_type: Optional[str] = Query(default=None),
    entity_id: Optional[uuid.UUID] = Query(default=None),
    action: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    logs = audit_service.list_audit_logs(
        db,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        limit=limit,
        offset=offset,
    )
    return [
        AuditLogResponse(
            id=log.id,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            action=log.action,
            actor_type=log.actor_type,
            actor_id=log.actor_id,
            actor_label=log.actor_label,
            details_json=log.details_json,
            created_at=log.created_at,
        )
        for log in logs
    ]


# ---------------------------------------------------------------------------
# MCP Connection Info (No secrets exposed)
# ---------------------------------------------------------------------------

@api_router.get("/mcp-info", tags=["MCP"])
def get_mcp_info(current_user: User = Depends(get_current_user)):
    settings = get_settings()
    endpoint = settings.MCP_PUBLIC_URL or f"{settings.APP_BASE_URL.rstrip('/')}/mcp"
    return {
        "server_name": "SpendPilot Procurement MCP",
        "endpoint": endpoint,
        "mount_path": "/mcp",
        "transport": "streamable-http",
        "stateless_http": True,
        "json_response": True,
        "auth": {
            "mode": settings.MCP_AUTH_MODE,
            "header": "Authorization: Bearer <MCP_BEARER_TOKEN>",
            "configured": bool(
                settings.MCP_BEARER_TOKEN
                and "REPLACE_WITH" not in settings.MCP_BEARER_TOKEN
                and len(settings.MCP_BEARER_TOKEN.strip()) >= 16
            ),
            "oauth_note": (
                "Static Bearer token auth is verified for local MCP clients and environments "
                "supporting custom headers. Claude.ai custom connectors typically require "
                "OAuth 2.1 with PKCE if custom headers are not exposed in your plan UI."
            ),
        },
        "tools": [
            "list_departments",
            "check_department_budget",
            "create_purchase_request",
            "list_purchase_requests",
            "get_purchase_request",
            "add_vendor_quote",
        ],
        "security_guardrails": [
            "Claude cannot approve or reject purchase requests.",
            "Claude cannot modify department budgets or issue purchase orders.",
            "All MCP-created purchase requests default to source=MCP_CLAUDE and status=DRAFT.",
            "All quotation totals are calculated deterministically on the server.",
        ],
        "instructions": (
            "Connect an MCP Streamable HTTP client to the endpoint above with the "
            "Authorization Bearer header set to your configured MCP_BEARER_TOKEN environment variable."
        ),
    }
