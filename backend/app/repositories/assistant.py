"""AI Assistant conversation repository."""
from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.models import Conversation, ConversationMessage


def create_conversation(
    db: Session,
    *,
    user_id: int,
    title: str | None = None,
    invoice_id: int | None = None,
    vendor_id: int | None = None,
) -> Conversation:
    conv = Conversation(
        user_id=user_id,
        title=title,
        invoice_id=invoice_id,
        vendor_id=vendor_id,
    )
    db.add(conv)
    db.flush()
    return conv


def get_conversation(db: Session, conversation_id: uuid.UUID, user_id: int) -> Conversation | None:
    stmt = select(Conversation).where(
        Conversation.id == conversation_id,
        Conversation.user_id == user_id,
    )
    return db.scalar(stmt)


def list_conversations(
    db: Session, user_id: int, *, limit: int = 50
) -> list[tuple[Conversation, int]]:
    stmt = (
        select(Conversation, func.count(ConversationMessage.id).label("msg_count"))
        .outerjoin(ConversationMessage, ConversationMessage.conversation_id == Conversation.id)
        .where(Conversation.user_id == user_id)
        .group_by(Conversation.id)
        .order_by(Conversation.updated_at.desc().nullslast(), Conversation.created_at.desc())
        .limit(limit)
    )
    return [(row[0], int(row[1])) for row in db.execute(stmt).all()]


def list_messages(
    db: Session, conversation_id: uuid.UUID, *, limit: int | None = None
) -> list[ConversationMessage]:
    stmt = (
        select(ConversationMessage)
        .where(ConversationMessage.conversation_id == conversation_id)
        .order_by(ConversationMessage.created_at.asc(), ConversationMessage.id.asc())
    )
    if limit is not None:
        # Fetch last N in chronological order
        sub = (
            select(ConversationMessage)
            .where(ConversationMessage.conversation_id == conversation_id)
            .order_by(ConversationMessage.created_at.desc(), ConversationMessage.id.desc())
            .limit(limit)
            .subquery()
        )
        stmt = select(ConversationMessage).from_statement(
            select(sub).order_by(sub.c.created_at.asc(), sub.c.id.asc())
        )
    return list(db.scalars(stmt).all())


def add_message(
    db: Session,
    *,
    conversation_id: uuid.UUID,
    role: str,
    content: str,
    structured: dict[str, Any] | None = None,
    tool_trace: list[dict[str, Any]] | None = None,
    model: str | None = None,
) -> ConversationMessage:
    msg = ConversationMessage(
        conversation_id=conversation_id,
        role=role,
        content=content,
        structured=structured,
        tool_trace=tool_trace,
        model=model,
    )
    db.add(msg)
    db.flush()
    return msg
