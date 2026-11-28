"""Audit log repository (append-only)."""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import AuditLog


def append_audit_log(
    db: Session,
    *,
    entity_type: str,
    entity_id: int,
    action: str,
    actor_user_id: int | None = None,
    actor_type: str = "USER",
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    """Insert an append-only audit log entry within the active transaction."""
    entry = AuditLog(
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        actor_user_id=actor_user_id,
        actor_type=actor_type,
        before=before,
        after=after,
        metadata_=metadata,
    )
    db.add(entry)
    db.flush()
    return entry


def list_entity_audit_logs(
    db: Session,
    entity_type: str,
    entity_id: int,
) -> list[AuditLog]:
    """Return chronological audit trail for a given entity."""
    stmt = (
        select(AuditLog)
        .where(AuditLog.entity_type == entity_type, AuditLog.entity_id == entity_id)
        .order_by(AuditLog.created_at.asc(), AuditLog.id.asc())
    )
    return list(db.scalars(stmt).all())
