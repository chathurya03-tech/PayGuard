"""Tests for LLM tool validation and mocked tool-calling orchestration."""
from __future__ import annotations

import json
from types import SimpleNamespace

from sqlalchemy.orm import Session

from app.llm.orchestrator import create_conversation_service, send_message_service
from app.llm.tools.registry import execute_tool
from app.models.models import User


class _MockLLMClient:
    model = "mock-gpt"

    def __init__(self, invoice_id: int):
        self.invoice_id = invoice_id
        self.turn = 0

    def chat_completion(self, *, messages, tools=None, response_format=None):
        self.turn += 1
        if self.turn == 1:
            tc = SimpleNamespace(
                id="call_1",
                function=SimpleNamespace(
                    name="get_invoice_discrepancies",
                    arguments=json.dumps({"invoice_id": self.invoice_id}),
                ),
            )
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="", tool_calls=[tc]))])
        payload = {
            "summary": f"Invoice #{self.invoice_id} was checked via backend tools.",
            "verified_facts": [{"statement": "No record found or discrepancies retrieved.", "source_call_ids": ["call_1"]}],
            "rule_conclusions": [],
            "recommendations": ["Review discrepancy details."],
            "missing_information": [],
        }
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload), tool_calls=None))]
        )


def test_tool_allowlist_and_validation(db_session: Session):
    ok, res, err = execute_tool(db_session, "drop_database", {})
    assert ok is False
    assert err == "TOOL_NOT_ALLOWED"

    ok2, res2, err2 = execute_tool(db_session, "get_invoice_details", {"invoice_id": -5})
    assert ok2 is False
    assert err2 == "INVALID_TOOL_ARGS"

    ok3, res3, err3 = execute_tool(db_session, "get_invoice_details", {"invoice_id": 999999})
    assert ok3 is True
    assert res3["found"] is False


def test_mocked_orchestrator_flow(db_session: Session, analyst_user: User):
    conv = create_conversation_service(db_session, user_id=analyst_user.id, invoice_id=1)
    reply = send_message_service(
        db_session,
        conv["id"],
        "Why was this invoice flagged?",
        user_id=analyst_user.id,
        llm_client=_MockLLMClient(invoice_id=1),
    )
    assistant_msg = reply["assistant_message"]
    assert len(assistant_msg["tool_trace"]) == 1
    assert assistant_msg["tool_trace"][0]["tool"] == "get_invoice_discrepancies"
    assert assistant_msg["structured"]["summary"].startswith("Invoice #1")
