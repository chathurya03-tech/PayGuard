"""Async tool-calling orchestrator for the LedgerPilot Investigation Assistant."""
from __future__ import annotations

import json
import time
import uuid
from collections import defaultdict, deque
from typing import Any

import anyio
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session_factory
from app.errors import NotFoundError, RateLimitedError
from app.llm.grounding import validate_grounding
from app.llm.openai_provider import OpenAIProvider
from app.llm.prompts import FINAL_ANSWER_SCHEMA, SYSTEM_PROMPT, render_markdown
from app.llm.provider import LLMProvider
from app.llm.tools.registry import execute_tool, get_openai_tool_definitions
from app.models.models import Invoice, Vendor
from app.repositories.assistant import (
    add_message,
    create_conversation,
    get_conversation,
    list_conversations,
    list_messages,
)
from app.repositories.audit import append_audit_log
from app.schemas.assistant import StructuredAnswer

_USER_TIMESTAMPS: dict[int, deque[float]] = defaultdict(deque)


def _check_rate_limit(user_id: int) -> None:
    limit = get_settings().ASSISTANT_RATE_LIMIT_PER_MINUTE
    now = time.monotonic()
    q = _USER_TIMESTAMPS[user_id]
    while q and now - q[0] > 60.0:
        q.popleft()
    if len(q) >= limit:
        raise RateLimitedError("Assistant rate limit exceeded. Please wait a minute.")
    q.append(now)


def _run_tool_in_thread(name: str, raw_args: dict[str, Any], user_id: int) -> tuple[bool, dict[str, Any], str | None]:
    factory = get_session_factory()
    with factory() as tool_db:
        ok, result, err_code = execute_tool(tool_db, name, raw_args)
        entity_id = int(raw_args.get("invoice_id") or raw_args.get("po_id") or raw_args.get("vendor_id") or 0)
        append_audit_log(
            tool_db,
            entity_type="assistant_tool",
            entity_id=entity_id,
            action="ASSISTANT_TOOL_READ",
            actor_user_id=user_id,
            actor_type="ASSISTANT_READ",
            metadata={"tool": name, "ok": ok, "error_code": err_code},
        )
        tool_db.commit()
        return ok, result, err_code


def _parse_structured(raw_text: str | None) -> tuple[StructuredAnswer | None, bool]:
    if not raw_text:
        return None, False
    text_str = raw_text.strip()
    if text_str.startswith("```"):
        lines = text_str.splitlines()
        if len(lines) >= 3:
            text_str = "\n".join(lines[1:-1]).strip()
    try:
        data = json.loads(text_str)
        return StructuredAnswer.model_validate(data), True
    except (json.JSONDecodeError, ValidationError):
        return None, False


def create_conversation_service(
    db: Session,
    *,
    user_id: int,
    invoice_id: int | None = None,
    vendor_id: int | None = None,
    title: str | None = None,
) -> dict[str, Any]:
    conv = create_conversation(
        db,
        user_id=user_id,
        title=title or (f"Invoice #{invoice_id} Investigation" if invoice_id else "New Investigation"),
        invoice_id=invoice_id,
        vendor_id=vendor_id,
    )
    db.commit()
    db.refresh(conv)
    return {
        "id": conv.id,
        "user_id": conv.user_id,
        "title": conv.title,
        "invoice_id": conv.invoice_id,
        "vendor_id": conv.vendor_id,
        "created_at": conv.created_at,
        "updated_at": conv.updated_at or conv.created_at,
        "message_count": 0,
    }


def list_conversations_service(db: Session, *, user_id: int) -> list[dict[str, Any]]:
    rows = list_conversations(db, user_id)
    return [
        {
            "id": conv.id,
            "user_id": conv.user_id,
            "title": conv.title,
            "invoice_id": conv.invoice_id,
            "vendor_id": conv.vendor_id,
            "created_at": conv.created_at,
            "updated_at": conv.updated_at or conv.created_at,
            "message_count": msg_count,
        }
        for conv, msg_count in rows
    ]


def get_conversation_messages_service(
    db: Session, conversation_id: uuid.UUID, *, user_id: int
) -> list[dict[str, Any]]:
    conv = get_conversation(db, conversation_id, user_id)
    if conv is None:
        raise NotFoundError("Conversation not found")
    msgs = list_messages(db, conversation_id)
    return [
        {
            "id": m.id,
            "role": m.role,
            "content": m.content,
            "structured": m.structured,
            "tool_trace": m.tool_trace,
            "warnings": None,
            "model": m.model,
            "created_at": m.created_at,
        }
        for m in msgs
    ]


async def send_message_service(
    conversation_id: uuid.UUID,
    content: str,
    *,
    user_id: int,
    provider: LLMProvider | None = None,
) -> dict[str, Any]:
    _check_rate_limit(user_id)
    settings = get_settings()

    def _load_conv_and_persist_user():
        factory = get_session_factory()
        with factory() as db:
            conv = get_conversation(db, conversation_id, user_id)
            if conv is None:
                raise NotFoundError("Conversation not found")

            history = list_messages(db, conversation_id, limit=settings.ASSISTANT_HISTORY_MESSAGES)
            ctx_parts = []
            if conv.invoice_id:
                inv = db.get(Invoice, conv.invoice_id)
                if inv:
                    ctx_parts.append(f"Currently selected invoice: id={inv.id}, number={inv.invoice_number}")
            if conv.vendor_id:
                v = db.get(Vendor, conv.vendor_id)
                if v:
                    ctx_parts.append(f"Currently selected vendor: id={v.id}, name={v.name}")

            if not conv.title or conv.title == "New Investigation":
                conv.title = content.strip()[:60]

            user_msg = add_message(db, conversation_id=conversation_id, role="user", content=content)
            db.commit()
            db.refresh(user_msg)
            return (
                [(m.role, m.content) for m in history],
                "\n".join(ctx_parts),
                {
                    "id": user_msg.id,
                    "role": user_msg.role,
                    "content": user_msg.content,
                    "structured": None,
                    "tool_trace": None,
                    "warnings": None,
                    "model": None,
                    "created_at": user_msg.created_at,
                },
            )

    history_pairs, context_text, user_msg_out = await anyio.to_thread.run_sync(_load_conv_and_persist_user)
    active_provider: LLMProvider = provider or OpenAIProvider()

    llm_messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    if context_text:
        llm_messages.append(
            {
                "role": "system",
                "content": f"SESSION CONTEXT (convenience default; still verify all facts via tools):\n{context_text}",
            }
        )
    for role, msg_text in history_pairs:
        llm_messages.append({"role": role, "content": msg_text})
    llm_messages.append({"role": "user", "content": content})

    tools = get_openai_tool_definitions()
    tool_trace: list[dict[str, Any]] = []
    tool_results_for_grounding: list[dict[str, Any]] = []
    valid_call_ids: set[str] = set()
    warnings: list[str] = []
    total_tool_calls = 0
    final_raw_text: str | None = None

    for _ in range(settings.ASSISTANT_MAX_TOOL_ITERATIONS):
        turn = await active_provider.create(messages=llm_messages, tools=tools, final_schema=FINAL_ANSWER_SCHEMA)
        if not turn.tool_calls:
            final_raw_text = turn.content
            break

        llm_messages.append(
            {
                "role": "assistant",
                "content": turn.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.name, "arguments": tc.arguments_json},
                    }
                    for tc in turn.tool_calls
                ],
            }
        )

        for tc in turn.tool_calls:
            if total_tool_calls >= settings.ASSISTANT_MAX_TOOL_CALLS:
                warnings.append("max_tool_calls_reached")
                break

            total_tool_calls += 1
            t0 = time.monotonic()
            try:
                raw_args = json.loads(tc.arguments_json or "{}")
            except json.JSONDecodeError:
                raw_args = {}

            ok, result, err_code = await anyio.to_thread.run_sync(
                _run_tool_in_thread, tc.name, raw_args, user_id
            )
            duration_ms = int((time.monotonic() - t0) * 1000)

            valid_call_ids.add(tc.id)
            tool_results_for_grounding.append(result)
            tool_trace.append(
                {
                    "call_id": tc.id,
                    "tool": tc.name,
                    "arguments": raw_args,
                    "ok": ok,
                    "duration_ms": duration_ms,
                    "error_code": err_code,
                }
            )
            llm_messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result, default=str),
                }
            )
    else:
        warnings.append("max_iterations_reached")
        final_turn = await active_provider.create(messages=llm_messages, tools=None, final_schema=FINAL_ANSWER_SCHEMA)
        final_raw_text = final_turn.content

    structured, valid_json = _parse_structured(final_raw_text)
    if not valid_json:
        # One repair attempt
        repair_msgs = llm_messages + [
            {"role": "assistant", "content": final_raw_text or ""},
            {"role": "user", "content": "Return ONLY a valid JSON object matching the required schema."},
        ]
        repair_turn = await active_provider.create(messages=repair_msgs, tools=None, final_schema=FINAL_ANSWER_SCHEMA)
        structured, valid_json = _parse_structured(repair_turn.content)
        if not valid_json:
            warnings.append("structured_output_invalid")
            structured = StructuredAnswer(
                summary=(final_raw_text or "Unable to generate response.")[:600],
                verified_facts=[],
                rule_conclusions=[],
                recommendations=[],
                missing_information=[],
            )

    assert structured is not None
    structured, grounding_warnings = validate_grounding(
        structured,
        valid_call_ids=valid_call_ids,
        tool_results=tool_results_for_grounding,
        context_text=context_text,
    )
    warnings.extend(grounding_warnings)
    rendered_md = render_markdown(structured)

    def _persist_assistant():
        factory = get_session_factory()
        with factory() as db:
            msg = add_message(
                db,
                conversation_id=conversation_id,
                role="assistant",
                content=rendered_md,
                structured=structured.model_dump(),
                tool_trace=tool_trace,
                model=active_provider.model,
            )
            db.commit()
            db.refresh(msg)
            return {
                "id": msg.id,
                "role": msg.role,
                "content": msg.content,
                "structured": structured.model_dump(),
                "tool_trace": tool_trace,
                "warnings": warnings,
                "model": msg.model,
                "created_at": msg.created_at,
            }

    assistant_msg_out = await anyio.to_thread.run_sync(_persist_assistant)
    return {
        "conversation_id": conversation_id,
        "user_message": user_msg_out,
        "assistant_message": assistant_msg_out,
    }
