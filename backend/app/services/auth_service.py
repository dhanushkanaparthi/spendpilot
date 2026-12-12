from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import UnauthorizedError
from app.core.security import create_access_token, verify_password
from app.models.entities import ActorType, User
from app.services.audit_service import append_audit_log


def authenticate_user(db: Session, email: str, password: str) -> tuple[User, str]:
    normalized_email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not user.is_active or not verify_password(password, user.password_hash):
        raise UnauthorizedError("Invalid email or password")

    token = create_access_token(
        subject=str(user.id),
        role=user.role,
        email=user.email,
    )
    append_audit_log(
        db,
        entity_type="auth",
        entity_id=user.id,
        action="USER_LOGIN",
        actor_type=ActorType.USER,
        actor_id=user.id,
        actor_label=f"{user.full_name} ({user.role})",
        details={"email": user.email},
    )
    db.commit()
    return user, token
