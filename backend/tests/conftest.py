from __future__ import annotations

import secrets
import sys
import uuid
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.core.database import Base, create_db_engine, get_db  # noqa: E402
from app.core.money import decimal_to_minor_units  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Department, User, UserRole  # noqa: E402


@pytest.fixture(scope="session")
def pg_test_schema():
    """Create a completely isolated PostgreSQL schema for tests and drop it on teardown."""
    settings = get_settings()
    schema_name = f"spendpilot_test_{uuid.uuid4().hex[:10]}"
    admin_engine = create_db_engine(settings.DATABASE_URL)

    with admin_engine.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema_name}"'))

    test_engine = create_db_engine(settings.DATABASE_URL, schema=schema_name)
    Base.metadata.create_all(bind=test_engine)

    try:
        yield schema_name, test_engine
    finally:
        test_engine.dispose()
        with admin_engine.begin() as conn:
            conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema_name}" CASCADE'))
        admin_engine.dispose()


@pytest.fixture()
def db_session_factory(pg_test_schema):
    _, test_engine = pg_test_schema
    factory = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    return factory


@pytest.fixture()
def seeded_env(db_session_factory):
    """Truncate test schema tables and insert clean fictional test fixtures per test."""
    db = db_session_factory()
    try:
        # Safe: only truncates inside the isolated spendpilot_test_* schema
        db.execute(
            text(
                "TRUNCATE TABLE audit_logs, purchase_orders, quote_line_items, "
                "vendor_quotes, purchase_requests, users, departments RESTART IDENTITY CASCADE"
            )
        )
        db.commit()

        eng = Department(
            code="ENG",
            name="Engineering",
            currency="INR",
            total_budget_minor=decimal_to_minor_units(Decimal("600000.00")),
            spent_budget_minor=0,
            fiscal_period="FY2026-27",
        )
        mkt = Department(
            code="MKT",
            name="Marketing",
            currency="INR",
            total_budget_minor=decimal_to_minor_units(Decimal("300000.00")),
            spent_budget_minor=0,
            fiscal_period="FY2026-27",
        )
        db.add_all([eng, mkt])
        db.flush()

        passwords = {
            "admin": secrets.token_urlsafe(12),
            "manager": secrets.token_urlsafe(12),
            "requester": secrets.token_urlsafe(12),
            "viewer": secrets.token_urlsafe(12),
        }

        admin = User(
            email="test.admin@spendpilot.demo",
            full_name="Test Admin",
            password_hash=hash_password(passwords["admin"]),
            role=UserRole.ADMIN.value,
            department_id=eng.id,
        )
        manager = User(
            email="test.manager@spendpilot.demo",
            full_name="Test Manager",
            password_hash=hash_password(passwords["manager"]),
            role=UserRole.MANAGER.value,
            department_id=eng.id,
        )
        requester = User(
            email="test.requester@spendpilot.demo",
            full_name="Test Requester",
            password_hash=hash_password(passwords["requester"]),
            role=UserRole.REQUESTER.value,
            department_id=eng.id,
        )
        viewer = User(
            email="test.viewer@spendpilot.demo",
            full_name="Test Viewer",
            password_hash=hash_password(passwords["viewer"]),
            role=UserRole.VIEWER.value,
            department_id=mkt.id,
        )
        db.add_all([admin, manager, requester, viewer])
        db.commit()

        yield {
            "eng": eng,
            "mkt": mkt,
            "admin": admin,
            "manager": manager,
            "requester": requester,
            "viewer": viewer,
            "passwords": passwords,
        }
    finally:
        db.close()


@pytest.fixture()
def client(db_session_factory, seeded_env):
    from app.mcp_server.server import set_mcp_session_factory_override

    set_mcp_session_factory_override(db_session_factory)
    app = create_app(use_fresh_mcp=True)

    def _override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()
    set_mcp_session_factory_override(None)


def auth_header(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
