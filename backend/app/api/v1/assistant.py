"""AI Investigation Assistant API routes (async for OpenAI calls)."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.deps import CurrentUser
from app.llm.orchestrator import (
    create_conversation_service,
    get_conversation_messages_service,
    list_conversations_service,
    send_message_service,
)
from app.schemas.assistant import (
    AssistantMessageResponse,
    AssistantStatusResponse,
    ConversationCreate,
    ConversationMessageResponse,
    ConversationResponse,
    MessageCreate,
)
from app.schemas.common import SuccessResponse

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.get("/status", response_model=SuccessResponse[AssistantStatusResponse])
def assistant_status(current_user: CurrentUser):
    settings = get_settings()
    return {
        "data": {
            "configured": settings.assistant_configured,
            "model": settings.OPENAI_MODEL if settings.assistant_configured else None,
        }
    }


@router.get("/conversations", response_model=SuccessResponse[list[ConversationResponse]])
def list_conversations(current_user: CurrentUser, db: Session = Depends(get_db)):
    return {"data": list_conversations_service(db, user_id=current_user["id"])}


@router.post("/conversations", response_model=SuccessResponse[ConversationResponse], status_code=201)
def create_conversation(
    payload: ConversationCreate,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    return {
        "data": create_conversation_service(
            db,
            user_id=current_user["id"],
            invoice_id=payload.invoice_id,
            vendor_id=payload.vendor_id,
            title=payload.title,
        )
    }


@router.get(
    "/conversations/{conversation_id}",
    response_model=SuccessResponse[list[ConversationMessageResponse]],
)
@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=SuccessResponse[list[ConversationMessageResponse]],
)
def get_messages(
    conversation_id: UUID,
    current_user: CurrentUser,
    db: Session = Depends(get_db),
):
    return {
        "data": get_conversation_messages_service(
            db, conversation_id, user_id=current_user["id"]
        )
    }


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=SuccessResponse[AssistantMessageResponse],
)
async def post_message(
    conversation_id: UUID,
    payload: MessageCreate,
    current_user: CurrentUser,
):
    return {
        "data": await send_message_service(
            conversation_id, payload.content, user_id=current_user["id"]
        )
    }
