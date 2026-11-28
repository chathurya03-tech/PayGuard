"""AI Assistant / conversation schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------

class ConversationCreate(BaseModel):
    """Payload for starting a new assistant conversation."""

    invoice_id: int | None = Field(
        default=None,
        description="Anchor the conversation to a specific invoice",
    )
    vendor_id: int | None = Field(
        default=None,
        description="Anchor the conversation to a specific vendor",
    )
    title: str | None = Field(
        default=None,
        max_length=255,
        description="Optional conversation title",
    )


class MessageCreate(BaseModel):
    """Payload for sending a user message to the assistant."""

    content: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="Message body",
    )


# ---------------------------------------------------------------------------
# Structured answer components
# ---------------------------------------------------------------------------

class VerifiedFact(BaseModel):
    """A single fact verified against source data."""

    statement: str = Field(..., description="Human-readable statement")
    source_call_ids: list[str] = Field(
        default_factory=list,
        description="Tool-call IDs that corroborate this fact",
    )


class StructuredAnswer(BaseModel):
    """Structured response from the AI assistant."""

    summary: str = Field(
        ...,
        max_length=600,
        description="Executive summary (≤ 600 chars)",
    )
    verified_facts: list[VerifiedFact] = Field(
        default_factory=list,
        description="Facts verified against source data",
    )
    rule_conclusions: list[VerifiedFact] = Field(
        default_factory=list,
        description="Conclusions derived from business rules",
    )
    recommendations: list[str] = Field(
        default_factory=list,
        description="Actionable recommendations",
    )
    missing_information: list[str] = Field(
        default_factory=list,
        description="Data gaps the assistant could not resolve",
    )


class ToolTraceEntry(BaseModel):
    """Record of a single tool invocation during answer generation."""

    call_id: str = Field(..., description="Unique call identifier")
    tool: str = Field(..., description="Tool / function name")
    arguments: dict = Field(
        default_factory=dict,
        description="Arguments passed to the tool",
    )
    ok: bool = Field(..., description="Whether the call succeeded")
    duration_ms: int = Field(..., description="Wall-clock duration in milliseconds")
    error_code: str | None = Field(
        default=None,
        description="Error code if the call failed",
    )


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

class ConversationMessageResponse(BaseModel):
    """Single message within a conversation."""

    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Message ID")
    role: str = Field(..., description="Message role (user | assistant | system)")
    content: str = Field(..., description="Message text content")
    structured: StructuredAnswer | None = Field(
        default=None,
        description="Structured answer (assistant messages only)",
    )
    tool_trace: list[ToolTraceEntry] | None = Field(
        default=None,
        description="Tool invocations made while generating this response",
    )
    warnings: list[str] | None = Field(
        default=None,
        description="Warnings emitted during answer generation",
    )
    model: str | None = Field(
        default=None,
        description="Model used to generate this message",
    )
    created_at: datetime = Field(..., description="Message timestamp")


class ConversationResponse(BaseModel):
    """Conversation metadata returned by list / create endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="Conversation UUID")
    user_id: int = Field(..., description="FK to owning user")
    title: str | None = Field(default=None, description="Conversation title")
    invoice_id: int | None = Field(default=None, description="Anchored invoice")
    vendor_id: int | None = Field(default=None, description="Anchored vendor")
    created_at: datetime = Field(..., description="Creation timestamp")
    updated_at: datetime = Field(..., description="Last update timestamp")
    message_count: int = Field(
        default=0,
        description="Total messages in this conversation",
    )


class AssistantStatusResponse(BaseModel):
    """Health / configuration status of the AI assistant."""

    configured: bool = Field(
        ...,
        description="Whether the assistant backend is configured",
    )
    model: str | None = Field(
        default=None,
        description="Model currently in use",
    )


class AssistantMessageResponse(BaseModel):
    """Payload returned after posting a user message (echo + reply)."""

    conversation_id: UUID = Field(..., description="Conversation UUID")
    user_message: ConversationMessageResponse = Field(
        ...,
        description="The user message that was sent",
    )
    assistant_message: ConversationMessageResponse = Field(
        ...,
        description="The assistant's reply",
    )
