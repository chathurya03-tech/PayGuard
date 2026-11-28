"""Database engine and session management."""
from __future__ import annotations

from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def get_engine(url: str | None = None):
    """Create a SQLAlchemy engine."""
    database_url = url or get_settings().DATABASE_URL
    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
        echo=False,
    )


_engine = None
_SessionLocal = None


def init_db(url: str | None = None):
    """Initialize the database engine and session factory."""
    global _engine, _SessionLocal
    _engine = get_engine(url)
    _SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False)


def get_session_factory() -> sessionmaker:
    """Return the session factory, initializing if needed."""
    global _SessionLocal
    if _SessionLocal is None:
        init_db()
    return _SessionLocal


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency that provides a database session."""
    factory = get_session_factory()
    session = factory()
    try:
        yield session
    finally:
        session.close()


def get_db_engine():
    """Return the global engine."""
    global _engine
    if _engine is None:
        init_db()
    return _engine
