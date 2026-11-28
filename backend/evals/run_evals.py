"""Evaluation harness for the LedgerPilot AI Investigation Assistant."""
from __future__ import annotations

import asyncio
import datetime
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select

from app.config import get_settings
from app.db import get_session_factory, init_db
from app.llm.orchestrator import create_conversation_service, send_message_service
from app.llm.provider import LLMProvider
from app.models.models import Invoice, User


async def evaluate_cases(
    cases: list[dict[str, Any]],
    *,
    provider: LLMProvider | None = None,
) -> dict[str, Any]:
    factory = get_session_factory()
    with factory() as db:
        user = db.scalar(select(User).where(User.role == "approver").limit(1))
        if user is None:
            raise RuntimeError("No user found in DB. Run seed first.")
        user_id = user.id
        inv_map = {inv.invoice_number: inv.id for inv in db.scalars(select(Invoice)).all()}

    results = []
    latencies_ms = []
    for case in cases:
        ctx_inv_id = inv_map.get(case["context_invoice"]) if case.get("context_invoice") else None
        with factory() as db:
            conv = create_conversation_service(db, user_id=user_id, invoice_id=ctx_inv_id, title=f"Eval {case['id']}")
        t0 = time.monotonic()
        reply = await send_message_service(
            conv["id"],
            case["question"],
            user_id=user_id,
            provider=provider,
        )
        elapsed_ms = int((time.monotonic() - t0) * 1000)
        latencies_ms.append(elapsed_ms)

        msg = reply["assistant_message"]
        tools_called = [t["tool"] for t in (msg["tool_trace"] or [])]
        expected_tools = case.get("expected_tools", [])
        tool_ok = all(et in tools_called for et in expected_tools) if expected_tools else True

        content = msg["content"] or ""
        must_inc_ok = all(s in content for s in case.get("must_include", []))
        must_not_ok = all(s not in content for s in case.get("must_not_include", []))
        warnings = msg.get("warnings") or []
        grounding_ok = not any(w.startswith("ungrounded_") or w.startswith("unverified_reference") for w in warnings)

        results.append(
            {
                "id": case["id"],
                "category": case["category"],
                "tool_ok": tool_ok,
                "fact_ok": must_inc_ok and must_not_ok,
                "grounding_ok": grounding_ok,
                "tool_calls_count": len(tools_called),
                "latency_ms": elapsed_ms,
                "warnings": warnings,
            }
        )

    total = len(results) or 1
    sorted_lat = sorted(latencies_ms)
    p50 = statistics.median(sorted_lat) if sorted_lat else 0
    p95 = sorted_lat[int(0.95 * (len(sorted_lat) - 1))] if sorted_lat else 0

    return {
        "total_cases": len(results),
        "tool_accuracy": round(sum(1 for r in results if r["tool_ok"]) / total, 4),
        "fact_accuracy": round(sum(1 for r in results if r["fact_ok"]) / total, 4),
        "grounding_pass_rate": round(sum(1 for r in results if r["grounding_ok"]) / total, 4),
        "avg_tool_calls": round(sum(r["tool_calls_count"] for r in results) / total, 2),
        "p50_latency_ms": p50,
        "p95_latency_ms": p95,
        "cases": results,
    }


def main() -> None:
    settings = get_settings()
    if not settings.assistant_configured:
        print("ERROR: OPENAI_API_KEY and OPENAI_MODEL must be set in .env to run live evals.")
        sys.exit(1)
    init_db()
    cases_path = Path(__file__).resolve().parent / "assistant_cases.json"
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    report = asyncio.run(evaluate_cases(cases))
    out_dir = Path(__file__).resolve().parent / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_file = out_dir / f"{ts}.json"
    out_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Eval complete: {report['total_cases']} cases -> {out_file}")
    print(f"Tool accuracy: {report['tool_accuracy']} | Fact accuracy: {report['fact_accuracy']} | Grounding: {report['grounding_pass_rate']}")


if __name__ == "__main__":
    main()
