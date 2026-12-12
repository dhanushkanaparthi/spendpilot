"""Idempotent demonstration data seed script for SpendPilot.

Run from repo root:
    .venv/Scripts/python.exe scripts/seed.py

Demo user passwords are read strictly from environment variables (.env).
No passwords are hardcoded in this script.
"""
from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.database import get_session_factory  # noqa: E402
from app.core.money import decimal_to_minor_units  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models import (  # noqa: E402
    ActorType,
    Department,
    PurchaseRequest,
    PurchaseRequestSource,
    PurchaseRequestStatus,
    User,
    UserRole,
)
from app.schemas.api import (  # noqa: E402
    PurchaseRequestCreate,
    QuoteLineItemInput,
    VendorQuoteCreate,
)
from app.services.audit_service import append_audit_log  # noqa: E402
from app.services.procurement_service import create_purchase_request  # noqa: E402


DEMO_DEPARTMENTS = [
    ("ENG", "Engineering", "600000.00", "FY2026-27"),
    ("MKT", "Marketing", "300000.00", "FY2026-27"),
    ("OPS", "Operations", "400000.00", "FY2026-27"),
    ("HR", "Human Resources", "200000.00", "FY2026-27"),
]


def _is_usable_password(pwd: str) -> bool:
    return bool(pwd) and "REPLACE_WITH" not in pwd and len(pwd) >= 6


def seed() -> None:
    settings = get_settings()
    session_local = get_session_factory()
    db = session_local()

    try:
        # 1. Seed Departments (idempotent)
        dept_map: dict[str, Department] = {}
        for code, name, budget_str, fiscal in DEMO_DEPARTMENTS:
            dept = db.scalar(select(Department).where(Department.code == code))
            if dept is None:
                dept = Department(
                    code=code,
                    name=name,
                    currency="INR",
                    total_budget_minor=decimal_to_minor_units(Decimal(budget_str)),
                    spent_budget_minor=0,
                    fiscal_period=fiscal,
                )
                db.add(dept)
                db.flush()
                print(f"[seed] Created department: {name} ({code}) - INR {budget_str}")
            else:
                print(f"[seed] Department already exists: {code}")
            dept_map[code] = dept
        db.commit()

        # 2. Seed Demo Users strictly from env variables
        user_specs = [
            (
                "SEED_DEMO_ADMIN_PASSWORD",
                settings.SEED_DEMO_ADMIN_EMAIL,
                settings.SEED_DEMO_ADMIN_PASSWORD,
                "Aarav Mehta",
                UserRole.ADMIN.value,
                dept_map["OPS"].id,
            ),
            (
                "SEED_DEMO_MANAGER_PASSWORD",
                settings.SEED_DEMO_MANAGER_EMAIL,
                settings.SEED_DEMO_MANAGER_PASSWORD,
                "Priya Nair",
                UserRole.MANAGER.value,
                dept_map["ENG"].id,
            ),
            (
                "SEED_DEMO_REQUESTER_PASSWORD",
                settings.SEED_DEMO_REQUESTER_EMAIL,
                settings.SEED_DEMO_REQUESTER_PASSWORD,
                "Rohan Kulkarni",
                UserRole.REQUESTER.value,
                dept_map["ENG"].id,
            ),
        ]

        missing_passwords: list[str] = []
        created_users: dict[str, User] = {}
        for env_name, email, pwd, full_name, role, dept_id in user_specs:
            norm_email = email.strip().lower()
            existing_user = db.scalar(select(User).where(User.email == norm_email))
            if existing_user:
                created_users[role] = existing_user
                print(f"[seed] User already exists: {norm_email} ({role})")
                continue
            if not _is_usable_password(pwd):
                missing_passwords.append(env_name)
                print(f"[seed] Skipped user {norm_email} ({role}): {env_name} not configured")
                continue
            user = User(
                email=norm_email,
                full_name=full_name,
                password_hash=hash_password(pwd),
                role=role,
                department_id=dept_id,
                is_active=True,
            )
            db.add(user)
            db.flush()
            created_users[role] = user
            append_audit_log(
                db,
                entity_type="auth",
                entity_id=user.id,
                action="DEMO_USER_SEEDED",
                actor_type=ActorType.SYSTEM,
                actor_label="SpendPilot Seed Script",
                details={"email": norm_email, "role": role},
            )
            print(f"[seed] Created user: {norm_email} ({role})")
        db.commit()

        requester = created_users.get(UserRole.REQUESTER.value)

        # 3. Seed Laptop Procurement Scenario (3 vendor quotes reconciling exactly)
        laptop_title = "Engineering Team Laptop Refresh (10 Units)"
        existing_laptop = db.scalar(select(PurchaseRequest).where(PurchaseRequest.title == laptop_title))
        if existing_laptop is None:
            pr = create_purchase_request(
                db,
                PurchaseRequestCreate(
                    title=laptop_title,
                    category="Hardware",
                    department_id=dept_map["ENG"].id,
                    currency="INR",
                    description=(
                        "Procurement of 10 developer laptops (14-inch, 16GB RAM, 512GB SSD) "
                        "for incoming and upgrading engineers in Q4."
                    ),
                    recommendation_notes=(
                        "External comparison note: Vendor B (CloudGear IT Solutions) offers the lowest "
                        "total landed cost at INR 4,95,000.00 (INR 45,000 below Vendor A and INR 25,000 "
                        "below Vendor C) with 7-day delivery and Net 30 payment terms."
                    ),
                    quotes=[
                        VendorQuoteCreate(
                            vendor_name="Vendor A - Apex Compute Pvt Ltd",
                            vendor_email="sales@apexcompute.demo",
                            vendor_address="Indiranagar, Bengaluru 560038",
                            quote_reference="APX-2026-884",
                            delivery_days=10,
                            payment_terms="Net 15",
                            warranty_terms="2 Years Standard Depot Warranty",
                            notes="Includes onsite imaging and logistics.",
                            line_items=[
                                QuoteLineItemInput(
                                    description="ProBook 14\" Developer Laptop (i7 / 16GB / 512GB)",
                                    quantity="10",
                                    unit_price="45000.00",
                                ),
                                QuoteLineItemInput(
                                    description="Onsite Imaging & Logistics Service",
                                    quantity="1",
                                    unit_price="9000.00",
                                ),
                            ],
                            tax="81000.00",  # Total: 4,59,000 + 81,000 = INR 5,40,000.00
                        ),
                        VendorQuoteCreate(
                            vendor_name="Vendor B - CloudGear IT Solutions",
                            vendor_email="quotes@cloudgear.demo",
                            vendor_address="HSR Layout, Bengaluru 560102",
                            quote_reference="CGR-2026-312",
                            delivery_days=7,
                            payment_terms="Net 30",
                            warranty_terms="3 Years Onsite Next-Business-Day",
                            notes="Best overall value with fastest delivery and longest warranty.",
                            is_recommended_externally=True,
                            line_items=[
                                QuoteLineItemInput(
                                    description="UltraDev 14\" Laptop (i7 / 16GB / 512GB)",
                                    quantity="10",
                                    unit_price="40000.00",
                                ),
                                QuoteLineItemInput(
                                    description="Protective Sleeve & 65W USB-C Adapter",
                                    quantity="10",
                                    unit_price="2300.00",
                                ),
                            ],
                            tax="72000.00",  # Total: 4,23,000 + 72,000 = INR 4,95,000.00
                        ),
                        VendorQuoteCreate(
                            vendor_name="Vendor C - NexGen Workstations",
                            vendor_email="enterprise@nexgenws.demo",
                            vendor_address="Koramangala, Bengaluru 560095",
                            quote_reference="NGW-2026-509",
                            delivery_days=5,
                            payment_terms="50% Advance, 50% on Delivery",
                            warranty_terms="3 Years Onsite Warranty",
                            notes="Fastest delivery, requires partial advance payment.",
                            line_items=[
                                QuoteLineItemInput(
                                    description="Latitude 14\" Workstation (i7 / 16GB / 512GB)",
                                    quantity="10",
                                    unit_price="42500.00",
                                ),
                                QuoteLineItemInput(
                                    description="3-Year Onsite Warranty Upgrade",
                                    quantity="10",
                                    unit_price="1850.00",
                                ),
                            ],
                            tax="76500.00",  # Total: 4,43,500 + 76,500 = INR 5,20,000.00
                        ),
                    ],
                ),
                actor_type=ActorType.USER if requester else ActorType.SYSTEM,
                actor_id=requester.id if requester else None,
                actor_label=f"{requester.full_name} ({requester.role})" if requester else "SpendPilot Seed Script",
                source=PurchaseRequestSource.WEB_UI,
            )
            # Pre-select Vendor B (₹4,95,000) and leave in DRAFT for demo flexibility
            vendor_b = next(q for q in pr.quotes if "Vendor B" in q.vendor_name)
            pr_row = db.get(PurchaseRequest, pr.id)
            pr_row.selected_quote_id = vendor_b.id
            pr_row.estimated_amount_minor = vendor_b.total_minor
            db.commit()
            print(f"[seed] Created laptop scenario: {pr.request_number} (3 quotes, Vendor B selected)")
        else:
            print(f"[seed] Laptop scenario already exists: {existing_laptop.request_number}")

        # 4. Seed Secondary Demo PR: Marketing Design & Analytics Suite
        mkt_title = "Annual Design & Campaign Analytics Licenses"
        if db.scalar(select(PurchaseRequest).where(PurchaseRequest.title == mkt_title)) is None:
            pr_mkt = create_purchase_request(
                db,
                PurchaseRequestCreate(
                    title=mkt_title,
                    category="Software",
                    department_id=dept_map["MKT"].id,
                    currency="INR",
                    description="Renewal of annual collaborative design and campaign attribution seats for Marketing.",
                    quotes=[
                        VendorQuoteCreate(
                            vendor_name="PixelCraft Cloud India",
                            vendor_email="billing@pixelcraft.demo",
                            quote_reference="PXC-2026-101",
                            delivery_days=1,
                            payment_terms="Net 30",
                            warranty_terms="Annual SLA 99.9%",
                            line_items=[
                                QuoteLineItemInput(
                                    description="Team Design Suite Seat (Annual)",
                                    quantity="6",
                                    unit_price="12000.00",
                                ),
                            ],
                            tax="12960.00",  # 72,000 + 18% GST = 84,960.00
                        ),
                    ],
                ),
                actor_type=ActorType.SYSTEM,
                actor_label="SpendPilot Seed Script",
                source=PurchaseRequestSource.WEB_UI,
            )
            pr_mkt_row = db.get(PurchaseRequest, pr_mkt.id)
            pr_mkt_row.selected_quote_id = pr_mkt.quotes[0].id
            pr_mkt_row.status = PurchaseRequestStatus.PENDING_APPROVAL.value
            db.commit()
            print(f"[seed] Created Marketing PR: {pr_mkt.request_number} (PENDING_APPROVAL)")
        else:
            print("[seed] Marketing PR already exists")

        if missing_passwords:
            print(
                "[seed] NOTICE: Set these variables in .env privately and re-run seed.py "
                f"to create demo accounts: {', '.join(missing_passwords)}"
            )
        print("[seed] Done.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
