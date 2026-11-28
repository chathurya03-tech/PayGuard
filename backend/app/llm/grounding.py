"""Grounding validation for LLM structured answers."""
from __future__ import annotations

import json
import re
from typing import Any

from app.schemas.assistant import StructuredAnswer

_REF_TOKEN_RE = re.compile(r"\b(?:INV|PO|GRN|NOV|SIE|GL|BOS|APX)[-\s]?\d{3,6}(?:-\d{3,6})?\b", re.IGNORECASE)


def validate_grounding(
    answer: StructuredAnswer,
    *,
    valid_call_ids: set[str],
    tool_results: list[dict[str, Any]],
    context_text: str = "",
) -> tuple[StructuredAnswer, list[str]]:
    """Verify source_call_ids and reference tokens against actual tool outputs."""
    warnings: list[str] = []

    kept_facts = []
    for fact in answer.verified_facts:
        valid_refs = [cid for cid in fact.source_call_ids if cid in valid_call_ids]
        if not valid_refs:
            warnings.append("ungrounded_fact_removed")
        else:
            kept_facts.append(fact.model_copy(update={"source_call_ids": valid_refs}))

    grounded = answer.model_copy(update={"verified_facts": kept_facts})

    corpus = json.dumps(tool_results, default=str) + "\n" + context_text
    corpus_upper = corpus.upper()

    answer_text = " ".join(
        [
            grounded.summary,
            *(f.statement for f in grounded.verified_facts),
            *(c.statement for c in grounded.rule_conclusions),
            *grounded.recommendations,
        ]
    )
    seen_warnings = set(warnings)
    for match in _REF_TOKEN_RE.findall(answer_text):
        token = match.strip()
        if token.upper() not in corpus_upper:
            w = f"unverified_reference:{token}"
            if w not in seen_warnings:
                warnings.append(w)
                seen_warnings.add(w)

    return grounded, warnings
