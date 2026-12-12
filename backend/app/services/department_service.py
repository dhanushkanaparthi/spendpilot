from __future__ import annotations

import uuid
from typing import List

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.money import decimal_to_minor_units, minor_units_to_decimal
from app.models.entities import ActorType, Department, User
from app.schemas.api import DepartmentCreate, DepartmentResponse, DepartmentUpdate
from app.services.audit_service import append_audit_log


def serialize_department(dept: Department) -> DepartmentResponse:
    avail = dept.total_budget_minor - dept.spent_budget_minor
    util = round((dept.spent_budget_minor / dept.total_budget_minor) * 100, 2) if dept.total_budget_minor > 0 else 0.0
    return DepartmentResponse(
        id=dept.id,
        code=dept.code,
        name=dept.name,
        currency=dept.currency,
        total_budget_minor=dept.total_budget_minor,
        spent_budget_minor=dept.spent_budget_minor,
        available_budget_minor=avail,
        total_budget=str(minor_units_to_decimal(dept.total_budget_minor)),
        spent_budget=str(minor_units_to_decimal(dept.spent_budget_minor)),
        available_budget=str(minor_units_to_decimal(avail)),
        utilization_percent=util,
        fiscal_period=dept.fiscal_period,
        created_at=dept.created_at,
        updated_at=dept.updated_at,
    )


def list_departments(db: Session) -> List[Department]:
    return list(db.scalars(select(Department).order_by(Department.name.asc())).all())


def get_department_by_id(db: Session, department_id: uuid.UUID) -> Department:
    dept = db.get(Department, department_id)
    if dept is None:
        raise NotFoundError("Department not found")
    return dept


def get_department_by_code(db: Session, code: str) -> Department:
    dept = db.scalar(select(Department).where(Department.code == code.strip().upper()))
    if dept is None:
        raise NotFoundError(f"Department '{code}' not found")
    return dept


def create_department(db: Session, payload: DepartmentCreate, actor: User) -> Department:
    existing = db.scalar(select(Department).where(Department.code == payload.code))
    if existing:
        raise ConflictError(f"Department with code '{payload.code}' already exists")

    total_minor = decimal_to_minor_units(payload.total_budget, "total_budget")
    dept = Department(
        code=payload.code,
        name=payload.name.strip(),
        currency=payload.currency,
        total_budget_minor=total_minor,
        spent_budget_minor=0,
        fiscal_period=payload.fiscal_period.strip(),
    )
    db.add(dept)
    db.flush()

    append_audit_log(
        db,
        entity_type="department",
        entity_id=dept.id,
        action="DEPARTMENT_CREATED",
        actor_type=ActorType.USER,
        actor_id=actor.id,
        actor_label=f"{actor.full_name} ({actor.role})",
        details={
            "code": dept.code,
            "name": dept.name,
            "currency": dept.currency,
            "total_budget_minor": dept.total_budget_minor,
        },
    )
    db.commit()
    db.refresh(dept)
    return dept


def update_department(
    db: Session,
    department_id: uuid.UUID,
    payload: DepartmentUpdate,
    actor: User,
) -> Department:
    dept = db.scalar(select(Department).where(Department.id == department_id).with_for_update())
    if dept is None:
        raise NotFoundError("Department not found")

    changes: dict = {}
    if payload.name is not None:
        changes["name"] = {"from": dept.name, "to": payload.name.strip()}
        dept.name = payload.name.strip()
    if payload.fiscal_period is not None:
        changes["fiscal_period"] = {"from": dept.fiscal_period, "to": payload.fiscal_period.strip()}
        dept.fiscal_period = payload.fiscal_period.strip()
    if payload.total_budget is not None:
        new_total_minor = decimal_to_minor_units(payload.total_budget, "total_budget")
        if new_total_minor < dept.spent_budget_minor:
            raise ValidationError(
                "Total budget cannot be reduced below already spent budget",
                details={
                    "spent_budget_minor": dept.spent_budget_minor,
                    "requested_total_budget_minor": new_total_minor,
                },
            )
        changes["total_budget_minor"] = {"from": dept.total_budget_minor, "to": new_total_minor}
        dept.total_budget_minor = new_total_minor

    if changes:
        append_audit_log(
            db,
            entity_type="department",
            entity_id=dept.id,
            action="BUDGET_UPDATED",
            actor_type=ActorType.USER,
            actor_id=actor.id,
            actor_label=f"{actor.full_name} ({actor.role})",
            details=changes,
        )
        db.commit()
        db.refresh(dept)
    return dept
