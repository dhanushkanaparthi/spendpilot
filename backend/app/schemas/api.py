from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.money import decimal_to_minor_units, validate_currency
from app.models.entities import (
    PurchaseOrderStatus,
    PurchaseRequestSource,
    PurchaseRequestStatus,
    UserRole,
)


def _money_str_validator(value: Any, field_name: str) -> Decimal:
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError(f"{field_name} must be a decimal string or integer, not float")
    minor = decimal_to_minor_units(value, field_name=field_name)
    return (Decimal(minor) / Decimal("100")).quantize(Decimal("0.01"))


# ---------------------------------------------------------------------------
# Auth & Users
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=255)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: UserRole
    department_id: Optional[uuid.UUID] = None
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


# ---------------------------------------------------------------------------
# Departments & Budgets
# ---------------------------------------------------------------------------

class DepartmentCreate(BaseModel):
    code: str = Field(min_length=2, max_length=30)
    name: str = Field(min_length=2, max_length=120)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    total_budget: Decimal | str | int
    fiscal_period: str = Field(default="FY2026-27", min_length=2, max_length=30)

    @field_validator("code")
    @classmethod
    def _clean_code(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("currency")
    @classmethod
    def _check_currency(cls, v: str) -> str:
        return validate_currency(v)

    @field_validator("total_budget", mode="before")
    @classmethod
    def _check_budget(cls, v: Any) -> Decimal:
        return _money_str_validator(v, "total_budget")


class DepartmentUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    total_budget: Optional[Decimal | str | int] = None
    fiscal_period: Optional[str] = Field(default=None, min_length=2, max_length=30)

    @field_validator("total_budget", mode="before")
    @classmethod
    def _check_budget(cls, v: Any) -> Optional[Decimal]:
        if v is None:
            return None
        return _money_str_validator(v, "total_budget")


class DepartmentResponse(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    currency: str
    total_budget_minor: int
    spent_budget_minor: int
    available_budget_minor: int
    total_budget: str
    spent_budget: str
    available_budget: str
    utilization_percent: float
    fiscal_period: str
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Quotes & Line Items
# ---------------------------------------------------------------------------

class QuoteLineItemInput(BaseModel):
    description: str = Field(min_length=1, max_length=300)
    quantity: Decimal | str | int
    unit_price: Decimal | str | int

    @field_validator("quantity", mode="before")
    @classmethod
    def _check_qty(cls, v: Any) -> Decimal:
        if isinstance(v, bool) or isinstance(v, float):
            raise ValueError("quantity must be a decimal string or integer, not float")
        qty = Decimal(str(v).strip())
        if not qty.is_finite() or qty <= 0:
            raise ValueError("quantity must be greater than zero")
        return qty

    @field_validator("unit_price", mode="before")
    @classmethod
    def _check_unit_price(cls, v: Any) -> Decimal:
        return _money_str_validator(v, "unit_price")


class QuoteLineItemResponse(BaseModel):
    id: uuid.UUID
    description: str
    quantity: str
    unit_price_minor: int
    line_total_minor: int
    unit_price: str
    line_total: str


class VendorQuoteCreate(BaseModel):
    vendor_name: str = Field(min_length=1, max_length=180)
    vendor_email: Optional[EmailStr] = None
    vendor_address: Optional[str] = Field(default=None, max_length=500)
    quote_reference: Optional[str] = Field(default=None, max_length=100)
    currency: Optional[str] = Field(default=None, min_length=3, max_length=3)
    # Either provide line_items (server sums them) OR subtotal directly.
    subtotal: Optional[Decimal | str | int] = None
    tax: Decimal | str | int = Decimal("0.00")
    delivery_days: Optional[int] = Field(default=None, ge=0, le=3650)
    payment_terms: Optional[str] = Field(default=None, max_length=120)
    warranty_terms: Optional[str] = Field(default=None, max_length=200)
    notes: Optional[str] = Field(default=None, max_length=2000)
    is_recommended_externally: bool = False
    line_items: List[QuoteLineItemInput] = Field(default_factory=list)

    @field_validator("currency")
    @classmethod
    def _check_currency(cls, v: Optional[str]) -> Optional[str]:
        return validate_currency(v) if v is not None else None

    @field_validator("subtotal", mode="before")
    @classmethod
    def _check_subtotal(cls, v: Any) -> Optional[Decimal]:
        return _money_str_validator(v, "subtotal") if v is not None else None

    @field_validator("tax", mode="before")
    @classmethod
    def _check_tax(cls, v: Any) -> Decimal:
        return _money_str_validator(v, "tax")


class VendorQuoteUpdate(BaseModel):
    vendor_name: Optional[str] = Field(default=None, min_length=1, max_length=180)
    vendor_email: Optional[EmailStr] = None
    vendor_address: Optional[str] = Field(default=None, max_length=500)
    quote_reference: Optional[str] = Field(default=None, max_length=100)
    subtotal: Optional[Decimal | str | int] = None
    tax: Optional[Decimal | str | int] = None
    delivery_days: Optional[int] = Field(default=None, ge=0, le=3650)
    payment_terms: Optional[str] = Field(default=None, max_length=120)
    warranty_terms: Optional[str] = Field(default=None, max_length=200)
    notes: Optional[str] = Field(default=None, max_length=2000)
    is_recommended_externally: Optional[bool] = None
    line_items: Optional[List[QuoteLineItemInput]] = None

    @field_validator("subtotal", mode="before")
    @classmethod
    def _check_subtotal(cls, v: Any) -> Optional[Decimal]:
        return _money_str_validator(v, "subtotal") if v is not None else None

    @field_validator("tax", mode="before")
    @classmethod
    def _check_tax(cls, v: Any) -> Optional[Decimal]:
        return _money_str_validator(v, "tax") if v is not None else None


class VendorQuoteResponse(BaseModel):
    id: uuid.UUID
    purchase_request_id: uuid.UUID
    vendor_name: str
    vendor_email: Optional[str] = None
    vendor_address: Optional[str] = None
    quote_reference: Optional[str] = None
    currency: str
    subtotal_minor: int
    tax_minor: int
    total_minor: int
    subtotal: str
    tax: str
    total: str
    delivery_days: Optional[int] = None
    payment_terms: Optional[str] = None
    warranty_terms: Optional[str] = None
    notes: Optional[str] = None
    is_recommended_externally: bool
    line_items: List[QuoteLineItemResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Purchase Requests
# ---------------------------------------------------------------------------

class BudgetCheckResponse(BaseModel):
    department_code: str
    currency: str
    requested_amount_minor: int
    available_budget_minor: int
    requested_amount: str
    available_budget: str
    sufficient: bool
    shortfall_minor: int
    shortfall: str
    remaining_after_purchase_minor: int
    remaining_after_purchase: str


class PurchaseRequestCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=4000)
    category: str = Field(min_length=2, max_length=80)
    department_id: uuid.UUID
    currency: str = Field(default="INR", min_length=3, max_length=3)
    estimated_amount: Optional[Decimal | str | int] = None
    recommendation_notes: Optional[str] = Field(default=None, max_length=4000)
    quotes: List[VendorQuoteCreate] = Field(default_factory=list)

    @field_validator("currency")
    @classmethod
    def _check_currency(cls, v: str) -> str:
        return validate_currency(v)

    @field_validator("estimated_amount", mode="before")
    @classmethod
    def _check_estimated(cls, v: Any) -> Optional[Decimal]:
        return _money_str_validator(v, "estimated_amount") if v is not None else None


class PurchaseRequestUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    description: Optional[str] = Field(default=None, max_length=4000)
    category: Optional[str] = Field(default=None, min_length=2, max_length=80)
    department_id: Optional[uuid.UUID] = None
    estimated_amount: Optional[Decimal | str | int] = None
    selected_quote_id: Optional[uuid.UUID] = None
    recommendation_notes: Optional[str] = Field(default=None, max_length=4000)

    @field_validator("estimated_amount", mode="before")
    @classmethod
    def _check_estimated(cls, v: Any) -> Optional[Decimal]:
        return _money_str_validator(v, "estimated_amount") if v is not None else None


class ApproveRequestPayload(BaseModel):
    selected_quote_id: Optional[uuid.UUID] = None


class RejectRequestPayload(BaseModel):
    rejection_reason: str = Field(min_length=3, max_length=2000)


class PurchaseOrderSummary(BaseModel):
    id: uuid.UUID
    po_number: str
    vendor_name: str
    currency: str
    subtotal_minor: int
    tax_minor: int
    total_minor: int
    subtotal: str
    tax: str
    total: str
    status: PurchaseOrderStatus
    issued_at: datetime


class PurchaseRequestSummaryResponse(BaseModel):
    id: uuid.UUID
    request_number: str
    title: str
    category: str
    department_id: uuid.UUID
    department_code: str
    department_name: str
    requester_id: Optional[uuid.UUID] = None
    requester_name: Optional[str] = None
    source: PurchaseRequestSource
    status: PurchaseRequestStatus
    currency: str
    estimated_amount_minor: int
    estimated_amount: str
    approved_amount_minor: Optional[int] = None
    approved_amount: Optional[str] = None
    selected_quote_id: Optional[uuid.UUID] = None
    quote_count: int
    lowest_quote_minor: Optional[int] = None
    lowest_quote: Optional[str] = None
    po_number: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class PurchaseRequestDetailResponse(BaseModel):
    id: uuid.UUID
    request_number: str
    title: str
    description: Optional[str] = None
    category: str
    department_id: uuid.UUID
    department_code: str
    department_name: str
    requester_id: Optional[uuid.UUID] = None
    requester_name: Optional[str] = None
    source: PurchaseRequestSource
    status: PurchaseRequestStatus
    currency: str
    estimated_amount_minor: int
    estimated_amount: str
    selected_quote_id: Optional[uuid.UUID] = None
    approved_amount_minor: Optional[int] = None
    approved_amount: Optional[str] = None
    approved_by_name: Optional[str] = None
    approved_at: Optional[datetime] = None
    rejected_by_name: Optional[str] = None
    rejected_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    recommendation_notes: Optional[str] = None
    quotes: List[VendorQuoteResponse] = Field(default_factory=list)
    budget_check: BudgetCheckResponse
    purchase_order: Optional[PurchaseOrderSummary] = None
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Purchase Orders
# ---------------------------------------------------------------------------

class PurchaseOrderResponse(BaseModel):
    id: uuid.UUID
    po_number: str
    purchase_request_id: uuid.UUID
    request_number: str
    request_title: str
    vendor_quote_id: uuid.UUID
    department_id: uuid.UUID
    department_code: str
    department_name: str
    vendor_name: str
    vendor_email: Optional[str] = None
    vendor_address: Optional[str] = None
    currency: str
    subtotal_minor: int
    tax_minor: int
    total_minor: int
    subtotal: str
    tax: str
    total: str
    status: PurchaseOrderStatus
    issued_by_id: uuid.UUID
    issued_by_name: str
    issued_at: datetime
    line_items: List[QuoteLineItemResponse] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Audit Logs & Dashboard
# ---------------------------------------------------------------------------

class AuditLogResponse(BaseModel):
    id: uuid.UUID
    entity_type: str
    entity_id: uuid.UUID
    action: str
    actor_type: str
    actor_id: Optional[uuid.UUID] = None
    actor_label: str
    details_json: Dict[str, Any]
    created_at: datetime


class DashboardSummaryResponse(BaseModel):
    currency: str
    total_budget_minor: int
    total_spent_minor: int
    total_available_minor: int
    total_budget: str
    total_spent: str
    total_available: str
    overall_utilization_percent: float
    total_requests: int
    pending_approvals: int
    approved_requests: int
    rejected_requests: int
    draft_requests: int
    total_purchase_orders: int
    mcp_created_requests: int
    departments: List[DepartmentResponse]
    recent_audit_logs: List[AuditLogResponse]
