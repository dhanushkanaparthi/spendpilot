from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, List, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UserRole(str, enum.Enum):
    ADMIN = "ADMIN"
    MANAGER = "MANAGER"
    REQUESTER = "REQUESTER"
    VIEWER = "VIEWER"


class PurchaseRequestSource(str, enum.Enum):
    MCP_CLAUDE = "MCP_CLAUDE"
    WEB_UI = "WEB_UI"


class PurchaseRequestStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"


class PurchaseOrderStatus(str, enum.Enum):
    ISSUED = "ISSUED"
    CANCELLED = "CANCELLED"


class ActorType(str, enum.Enum):
    USER = "USER"
    MCP_CLIENT = "MCP_CLIENT"
    SYSTEM = "SYSTEM"


class Department(Base):
    __tablename__ = "departments"
    __table_args__ = (
        CheckConstraint("total_budget_minor >= 0", name="ck_departments_total_nonneg"),
        CheckConstraint("spent_budget_minor >= 0", name="ck_departments_spent_nonneg"),
        CheckConstraint(
            "spent_budget_minor <= total_budget_minor",
            name="ck_departments_spent_lte_total",
        ),
        Index("ix_departments_code", "code"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    total_budget_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    spent_budget_minor: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    fiscal_period: Mapped[str] = mapped_column(String(30), nullable=False, default="FY2026-27")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    users: Mapped[List["User"]] = relationship("User", back_populates="department")
    purchase_requests: Mapped[List["PurchaseRequest"]] = relationship(
        "PurchaseRequest", back_populates="department"
    )

    @property
    def available_budget_minor(self) -> int:
        return self.total_budget_minor - self.spent_budget_minor


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "role IN ('ADMIN', 'MANAGER', 'REQUESTER', 'VIEWER')",
            name="ck_users_role",
        ),
        Index("ix_users_email", "email"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(30), nullable=False, default=UserRole.REQUESTER.value)
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    department: Mapped[Optional["Department"]] = relationship("Department", back_populates="users")


class PurchaseRequest(Base):
    __tablename__ = "purchase_requests"
    __table_args__ = (
        CheckConstraint(
            "source IN ('MCP_CLAUDE', 'WEB_UI')",
            name="ck_purchase_requests_source",
        ),
        CheckConstraint(
            "status IN ('DRAFT', 'PENDING_APPROVAL', 'APPROVED', 'REJECTED', 'CANCELLED')",
            name="ck_purchase_requests_status",
        ),
        CheckConstraint("estimated_amount_minor >= 0", name="ck_pr_estimated_nonneg"),
        CheckConstraint(
            "approved_amount_minor IS NULL OR approved_amount_minor >= 0",
            name="ck_pr_approved_nonneg",
        ),
        Index("ix_pr_status", "status"),
        Index("ix_pr_department_id", "department_id"),
        Index("ix_pr_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    request_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    department_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False
    )
    requester_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    source: Mapped[str] = mapped_column(
        String(20), nullable=False, default=PurchaseRequestSource.WEB_UI.value
    )
    status: Mapped[str] = mapped_column(
        String(30), nullable=False, default=PurchaseRequestStatus.DRAFT.value
    )
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    estimated_amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)

    selected_quote_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("vendor_quotes.id", ondelete="SET NULL", use_alter=True, name="fk_pr_selected_quote"),
        nullable=True,
    )

    approved_amount_minor: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    approved_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    rejected_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    rejected_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Ordinary text notes supplied externally (e.g. from Claude). No AI runs in SpendPilot.
    recommendation_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Optional client/MCP idempotency key to prevent duplicate PR creation on retries.
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(120), unique=True, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    department: Mapped["Department"] = relationship("Department", back_populates="purchase_requests")
    requester: Mapped[Optional["User"]] = relationship("User", foreign_keys=[requester_id])
    approved_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[approved_by_id])
    rejected_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[rejected_by_id])
    quotes: Mapped[List["VendorQuote"]] = relationship(
        "VendorQuote",
        back_populates="purchase_request",
        foreign_keys="VendorQuote.purchase_request_id",
        cascade="all, delete-orphan",
        order_by="VendorQuote.total_minor.asc()",
    )
    purchase_order: Mapped[Optional["PurchaseOrder"]] = relationship(
        "PurchaseOrder", back_populates="purchase_request", uselist=False
    )


class VendorQuote(Base):
    __tablename__ = "vendor_quotes"
    __table_args__ = (
        CheckConstraint("subtotal_minor >= 0", name="ck_vq_subtotal_nonneg"),
        CheckConstraint("tax_minor >= 0", name="ck_vq_tax_nonneg"),
        CheckConstraint("total_minor >= 0", name="ck_vq_total_nonneg"),
        CheckConstraint("total_minor = subtotal_minor + tax_minor", name="ck_vq_total_reconciles"),
        CheckConstraint("delivery_days IS NULL OR delivery_days >= 0", name="ck_vq_delivery_nonneg"),
        Index("ix_vq_purchase_request_id", "purchase_request_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    purchase_request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("purchase_requests.id", ondelete="CASCADE"), nullable=False
    )
    vendor_name: Mapped[str] = mapped_column(String(180), nullable=False)
    vendor_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    vendor_address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    quote_reference: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    subtotal_minor: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    tax_minor: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    total_minor: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    delivery_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    payment_terms: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    warranty_terms: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_recommended_externally: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow
    )

    purchase_request: Mapped["PurchaseRequest"] = relationship(
        "PurchaseRequest",
        back_populates="quotes",
        foreign_keys=[purchase_request_id],
    )
    line_items: Mapped[List["QuoteLineItem"]] = relationship(
        "QuoteLineItem",
        back_populates="vendor_quote",
        cascade="all, delete-orphan",
        order_by="QuoteLineItem.created_at.asc()",
    )


class QuoteLineItem(Base):
    __tablename__ = "quote_line_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_qli_quantity_pos"),
        CheckConstraint("unit_price_minor >= 0", name="ck_qli_unit_price_nonneg"),
        CheckConstraint("line_total_minor >= 0", name="ck_qli_line_total_nonneg"),
        Index("ix_qli_vendor_quote_id", "vendor_quote_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    vendor_quote_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("vendor_quotes.id", ondelete="CASCADE"), nullable=False
    )
    description: Mapped[str] = mapped_column(String(300), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit_price_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    line_total_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    vendor_quote: Mapped["VendorQuote"] = relationship("VendorQuote", back_populates="line_items")


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"
    __table_args__ = (
        UniqueConstraint("purchase_request_id", name="uq_po_purchase_request_id"),
        CheckConstraint("status IN ('ISSUED', 'CANCELLED')", name="ck_po_status"),
        CheckConstraint("subtotal_minor >= 0", name="ck_po_subtotal_nonneg"),
        CheckConstraint("tax_minor >= 0", name="ck_po_tax_nonneg"),
        CheckConstraint("total_minor >= 0", name="ck_po_total_nonneg"),
        CheckConstraint("total_minor = subtotal_minor + tax_minor", name="ck_po_total_reconciles"),
        Index("ix_po_department_id", "department_id"),
        Index("ix_po_issued_at", "issued_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    po_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    purchase_request_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("purchase_requests.id", ondelete="RESTRICT"), nullable=False
    )
    vendor_quote_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("vendor_quotes.id", ondelete="RESTRICT"), nullable=False
    )
    department_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False
    )
    vendor_name: Mapped[str] = mapped_column(String(180), nullable=False)
    vendor_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    vendor_address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    subtotal_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    tax_minor: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    total_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=PurchaseOrderStatus.ISSUED.value
    )
    issued_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    purchase_request: Mapped["PurchaseRequest"] = relationship(
        "PurchaseRequest", back_populates="purchase_order"
    )
    vendor_quote: Mapped["VendorQuote"] = relationship("VendorQuote")
    department: Mapped["Department"] = relationship("Department")
    issued_by: Mapped["User"] = relationship("User")


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        CheckConstraint(
            "actor_type IN ('USER', 'MCP_CLIENT', 'SYSTEM')",
            name="ck_audit_actor_type",
        ),
        Index("ix_audit_entity", "entity_type", "entity_id"),
        Index("ix_audit_action", "action"),
        Index("ix_audit_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    action: Mapped[str] = mapped_column(String(60), nullable=False)
    actor_type: Mapped[str] = mapped_column(String(20), nullable=False, default=ActorType.USER.value)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    actor_label: Mapped[str] = mapped_column(String(150), nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
