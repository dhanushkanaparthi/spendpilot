"""Initial SpendPilot schema (7 core tables).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-12
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "departments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("code", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="INR"),
        sa.Column("total_budget_minor", sa.BigInteger(), nullable=False),
        sa.Column("spent_budget_minor", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("fiscal_period", sa.String(length=30), nullable=False, server_default="FY2026-27"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("code", name="uq_departments_code"),
        sa.CheckConstraint("total_budget_minor >= 0", name="ck_departments_total_nonneg"),
        sa.CheckConstraint("spent_budget_minor >= 0", name="ck_departments_spent_nonneg"),
        sa.CheckConstraint("spent_budget_minor <= total_budget_minor", name="ck_departments_spent_lte_total"),
    )
    op.create_index("ix_departments_code", "departments", ["code"])

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=30), nullable=False, server_default="REQUESTER"),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("departments.id", ondelete="SET NULL"), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.CheckConstraint("role IN ('ADMIN', 'MANAGER', 'REQUESTER', 'VIEWER')", name="ck_users_role"),
    )
    op.create_index("ix_users_email", "users", ["email"])

    op.create_table(
        "purchase_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("request_number", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("requester_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("source", sa.String(length=20), nullable=False, server_default="WEB_UI"),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="DRAFT"),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="INR"),
        sa.Column("estimated_amount_minor", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("selected_quote_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approved_amount_minor", sa.BigInteger(), nullable=True),
        sa.Column("approved_by_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejected_by_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("recommendation_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("request_number", name="uq_purchase_requests_request_number"),
        sa.CheckConstraint("source IN ('MCP_CLAUDE', 'WEB_UI')", name="ck_purchase_requests_source"),
        sa.CheckConstraint("status IN ('DRAFT', 'PENDING_APPROVAL', 'APPROVED', 'REJECTED', 'CANCELLED')", name="ck_purchase_requests_status"),
        sa.CheckConstraint("estimated_amount_minor >= 0", name="ck_pr_estimated_nonneg"),
        sa.CheckConstraint("approved_amount_minor IS NULL OR approved_amount_minor >= 0", name="ck_pr_approved_nonneg"),
    )
    op.create_index("ix_pr_status", "purchase_requests", ["status"])
    op.create_index("ix_pr_department_id", "purchase_requests", ["department_id"])
    op.create_index("ix_pr_created_at", "purchase_requests", ["created_at"])

    op.create_table(
        "vendor_quotes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("purchase_request_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("purchase_requests.id", ondelete="CASCADE"), nullable=False),
        sa.Column("vendor_name", sa.String(length=180), nullable=False),
        sa.Column("vendor_email", sa.String(length=255), nullable=True),
        sa.Column("vendor_address", sa.Text(), nullable=True),
        sa.Column("quote_reference", sa.String(length=100), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="INR"),
        sa.Column("subtotal_minor", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("tax_minor", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("total_minor", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("delivery_days", sa.Integer(), nullable=True),
        sa.Column("payment_terms", sa.String(length=120), nullable=True),
        sa.Column("warranty_terms", sa.String(length=200), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("is_recommended_externally", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("subtotal_minor >= 0", name="ck_vq_subtotal_nonneg"),
        sa.CheckConstraint("tax_minor >= 0", name="ck_vq_tax_nonneg"),
        sa.CheckConstraint("total_minor >= 0", name="ck_vq_total_nonneg"),
        sa.CheckConstraint("total_minor = subtotal_minor + tax_minor", name="ck_vq_total_reconciles"),
        sa.CheckConstraint("delivery_days IS NULL OR delivery_days >= 0", name="ck_vq_delivery_nonneg"),
    )
    op.create_index("ix_vq_purchase_request_id", "vendor_quotes", ["purchase_request_id"])

    op.create_foreign_key(
        "fk_pr_selected_quote",
        "purchase_requests",
        "vendor_quotes",
        ["selected_quote_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_table(
        "quote_line_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("vendor_quote_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("vendor_quotes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("description", sa.String(length=300), nullable=False),
        sa.Column("quantity", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("unit_price_minor", sa.BigInteger(), nullable=False),
        sa.Column("line_total_minor", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("quantity > 0", name="ck_qli_quantity_pos"),
        sa.CheckConstraint("unit_price_minor >= 0", name="ck_qli_unit_price_nonneg"),
        sa.CheckConstraint("line_total_minor >= 0", name="ck_qli_line_total_nonneg"),
    )
    op.create_index("ix_qli_vendor_quote_id", "quote_line_items", ["vendor_quote_id"])

    op.create_table(
        "purchase_orders",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("po_number", sa.String(length=40), nullable=False),
        sa.Column("purchase_request_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("purchase_requests.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("vendor_quote_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("vendor_quotes.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("vendor_name", sa.String(length=180), nullable=False),
        sa.Column("vendor_email", sa.String(length=255), nullable=True),
        sa.Column("vendor_address", sa.Text(), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="INR"),
        sa.Column("subtotal_minor", sa.BigInteger(), nullable=False),
        sa.Column("tax_minor", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("total_minor", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="ISSUED"),
        sa.Column("issued_by_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("po_number", name="uq_purchase_orders_po_number"),
        sa.UniqueConstraint("purchase_request_id", name="uq_po_purchase_request_id"),
        sa.CheckConstraint("status IN ('ISSUED', 'CANCELLED')", name="ck_po_status"),
        sa.CheckConstraint("subtotal_minor >= 0", name="ck_po_subtotal_nonneg"),
        sa.CheckConstraint("tax_minor >= 0", name="ck_po_tax_nonneg"),
        sa.CheckConstraint("total_minor >= 0", name="ck_po_total_nonneg"),
        sa.CheckConstraint("total_minor = subtotal_minor + tax_minor", name="ck_po_total_reconciles"),
    )
    op.create_index("ix_po_department_id", "purchase_orders", ["department_id"])
    op.create_index("ix_po_issued_at", "purchase_orders", ["issued_at"])

    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("entity_type", sa.String(length=50), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(length=60), nullable=False),
        sa.Column("actor_type", sa.String(length=20), nullable=False, server_default="USER"),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_label", sa.String(length=150), nullable=False),
        sa.Column("details_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("actor_type IN ('USER', 'MCP_CLIENT', 'SYSTEM')", name="ck_audit_actor_type"),
    )
    op.create_index("ix_audit_entity", "audit_logs", ["entity_type", "entity_id"])
    op.create_index("ix_audit_action", "audit_logs", ["action"])
    op.create_index("ix_audit_created_at", "audit_logs", ["created_at"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("purchase_orders")
    op.drop_table("quote_line_items")
    op.drop_constraint("fk_pr_selected_quote", "purchase_requests", type_="foreignkey")
    op.drop_table("vendor_quotes")
    op.drop_table("purchase_requests")
    op.drop_table("users")
    op.drop_table("departments")
