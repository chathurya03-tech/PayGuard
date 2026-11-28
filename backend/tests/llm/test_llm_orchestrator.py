"""LLM orchestrator, grounding, sanitization, and eval-harness tests using FakeLLMProvider."""
from __future__ import annotations

import asyncio
import json

import pytest
from sqlalchemy.orm import Session

from app.llm.grounding import validate_grounding
from app.llm.orchestrator import create_conversation_service, send_message_service
from app.llm.provider import ProviderResponse, ProviderToolCall
from app.llm.tools.registry import execute_tool
from app.models.models import User
from app.schemas.assistant import StructuredAnswer, VerifiedFact
from evals.run_evals import evaluate_cases


class FakeLLMProvider:
    model = "fake-gpt-test"

    def __init__(self, turns: list[ProviderResponse]):
        self.turns = list(turns)
        self.idx = 0

    async def create(self, *, messages, tools=None, final_schema=None) -> ProviderResponse:
        resp = self.turns[min(self.idx, len(self.turns) - 1)]
        self.idx += 1
        return resp


def test_tool_allowlist_and_validation(db_session: Session):
    ok, res, err = execute_tool(db_session, "drop_database", {})
    assert ok is False and err == "UNKNOWN_TOOL"

    ok2, res2, err2 = execute_tool(db_session, "get_invoice_details", {"invoice_id": -1})
    assert ok2 is False and err2 == "INVALID_ARGUMENTS"

    ok3, res3, err3 = execute_tool(db_session, "get_invoice_details", {"invoice_id": 999999})
    assert ok3 is False and err3 == "NOT_FOUND"


def test_grounding_removes_uncited_and_flags_unverified_refs():
    ans = StructuredAnswer(
        summary="Invoice INV-999999 was checked.",
        verified_facts=[
            VerifiedFact(statement="Valid fact", source_call_ids=["call_1"]),
            VerifiedFact(statement="Fake fact", source_call_ids=["call_bogus"]),
        ],
        rule_conclusions=[],
        recommendations=[],
        missing_information=[],
    )
    grounded, warnings = validate_grounding(
        ans,
        valid_call_ids={"call_1"},
        tool_results=[{"ok": True, "data": {"invoice_number": "INV-102"}}],
    )
    assert len(grounded.verified_facts) == 1
    assert "ungrounded_fact_removed" in warnings
    assert any(w.startswith("unverified_reference:INV-999999") for w in warnings)


def test_async_orchestrator_with_fake_provider(db_session: Session, analyst_user: User):
    conv = create_conversation_service(db_session, user_id=analyst_user.id)
    fake = FakeLLMProvider(
        [
            ProviderResponse(
                tool_calls=[
                    ProviderToolCall(
                        id="call_1",
                        name="get_pending_approvals",
                        arguments_json=json.dumps({"limit": 10}),
                    )
                ]
            ),
            ProviderResponse(
                content=json.dumps(
                    {
                        "summary": "Checked pending approvals.",
                        "verified_facts": [
                            {"statement": "Pending approvals retrieved.", "source_call_ids": ["call_1"]}
                        ],
                        "rule_conclusions": [],
                        "recommendations": [],
                        "missing_information": [],
                    }
                )
            ),
        ]
    )
    reply = asyncio.run(
        send_message_service(conv["id"], "Which invoices are pending?", user_id=analyst_user.id, provider=fake)
    )
    am = reply["assistant_message"]
    assert am["tool_trace"][0]["tool"] == "get_pending_approvals"
    assert am["structured"]["summary"] == "Checked pending approvals."


def test_eval_harness_with_fake_provider(db_session: Session, approver_user: User):
    fake = FakeLLMProvider(
        [
            ProviderResponse(
                tool_calls=[
                    ProviderToolCall(
                        id="c1",
                        name="get_discrepancy_summary",
                        arguments_json=json.dumps(
                            {"vendor_id": None, "severity": "CRITICAL", "kind": None, "date_from": None, "date_to": None}
                        ),
                    )
                ]
            ),
            ProviderResponse(
                content=json.dumps(
                    {
                        "summary": "CRITICAL discrepancies summarized.",
                        "verified_facts": [{"statement": "CRITICAL count checked.", "source_call_ids": ["c1"]}],
                        "rule_conclusions": [],
                        "recommendations": [],
                        "missing_information": [],
                    }
                )
            ),
        ]
    )
    report = asyncio.run(
        evaluate_cases(
            [
                {
                    "id": "t1",
                    "category": "summary",
                    "question": "List CRITICAL discrepancies",
                    "expected_tools": ["get_discrepancy_summary"],
                    "must_include": ["CRITICAL"],
                    "must_not_include": [],
                }
            ],
            provider=fake,
        )
    )
    assert report["total_cases"] == 1
    assert report["tool_accuracy"] == 1.0
    assert report["fact_accuracy"] == 1.0
