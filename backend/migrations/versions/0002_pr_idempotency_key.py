"""Add idempotency_key to purchase_requests for safe MCP retries.

Revision ID: 0002_pr_idempotency_key
Revises: 0001_initial_schema
Create Date: 2026-12-13
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0002_pr_idempotency_key"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "purchase_requests",
        sa.Column("idempotency_key", sa.String(length=120), nullable=True),
    )
    op.create_unique_constraint(
        "uq_purchase_requests_idempotency_key",
        "purchase_requests",
        ["idempotency_key"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_purchase_requests_idempotency_key",
        "purchase_requests",
        type_="unique",
    )
    op.drop_column("purchase_requests", "idempotency_key")
