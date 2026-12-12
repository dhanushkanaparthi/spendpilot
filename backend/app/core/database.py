from __future__ import annotations

from collections.abc import Generator
from typing import Optional

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Base declarative class for all SpendPilot ORM models."""


def create_db_engine(
    database_url: Optional[str] = None,
    schema: Optional[str] = None,
) -> Engine:
    settings = get_settings()
    url = database_url or settings.DATABASE_URL

    connect_args: dict = {}
    if schema:
        # Restrict PostgreSQL search_path safely for isolated test schemas
        connect_args["options"] = f"-c search_path={schema}"

    return create_engine(
        url,
        pool_size=3,
        max_overflow=2,
        pool_timeout=30,
        pool_recycle=1800,
        pool_pre_ping=True,
        connect_args=connect_args,
        future=True,
    )


_engine: Optional[Engine] = None
_SessionLocal: Optional[sessionmaker[Session]] = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_db_engine(
            settings.DATABASE_URL,
            schema=settings.TEST_DATABASE_SCHEMA or None,
        )
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(
            bind=get_engine(),
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
            class_=Session,
        )
    return _SessionLocal


def get_db() -> Generator[Session, None, None]:
    session_local = get_session_factory()
    db = session_local()
    try:
        yield db
    finally:
        db.close()


def check_db_health() -> bool:
    """Perform a lightweight SELECT 1 against PostgreSQL."""
    engine = get_engine()
    with engine.connect() as conn:
        result = conn.execute(text("SELECT 1")).scalar_one()
        return result == 1
