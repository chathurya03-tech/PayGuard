"""Pytest fixtures for LedgerPilot backend tests (uses TEST_DATABASE_URL)."""
from __future__ import annotations

import os
from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db, get_engine, get_session_factory, init_db
from app.main import app
from app.models.models import User
from app.security import create_access_token, hash_password


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    settings = get_settings()
    test_url = os.environ.get("TEST_DATABASE_URL") or settings.TEST_DATABASE_URL
    init_db(test_url)
    yield


@pytest.fixture(autouse=True)
def clean_tables() -> Generator[None, None, None]:
    factory = get_session_factory()
    with factory() as db:
        db.execute(
            text(
                "TRUNCATE TABLE conversation_messages, conversations, investigation_notes, "
                "approvals, discrepancies, reconciliation_line_results, reconciliation_runs, "
                "invoice_items, invoices, goods_receipt_items, goods_receipts, "
                "purchase_order_items, purchase_orders, vendors, users RESTART IDENTITY CASCADE"
            )
        )
        db.commit()
    yield


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    factory = get_session_factory()
    with factory() as db:
        yield db


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def approver_user(db_session: Session) -> User:
    u = User(
        email="approver@test.dev",
        password_hash=hash_password("TestPass123!"),
        full_name="Test Approver",
        role="approver",
        is_active=True,
    )
    db_session.add(u)
    db_session.commit()
    db_session.refresh(u)
    return u


@pytest.fixture()
def analyst_user(db_session: Session) -> User:
    u = User(
        email="analyst@test.dev",
        password_hash=hash_password("TestPass123!"),
        full_name="Test Analyst",
        role="analyst",
        is_active=True,
    )
    db_session.add(u)
    db_session.commit()
    db_session.refresh(u)
    return u


@pytest.fixture()
def approver_headers(approver_user: User) -> dict[str, str]:
    token = create_access_token(
        {
            "sub": str(approver_user.id),
            "email": approver_user.email,
            "role": approver_user.role,
            "full_name": approver_user.full_name,
        }
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def analyst_headers(analyst_user: User) -> dict[str, str]:
    token = create_access_token(
        {
            "sub": str(analyst_user.id),
            "email": analyst_user.email,
            "role": analyst_user.role,
            "full_name": analyst_user.full_name,
        }
    )
    return {"Authorization": f"Bearer {token}"}
