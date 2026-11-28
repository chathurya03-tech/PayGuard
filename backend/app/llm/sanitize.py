"""Sanitization & size-capping helpers for untrusted DB text passed to the LLM."""
from __future__ import annotations

import json
import re
from typing import Any

_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")
MAX_TOOL_PAYLOAD_CHARS = 12000


def sanitize_untrusted_text(val: str | None, max_len: int = 200) -> dict[str, str] | None:
    """Strip control characters, collapse whitespace, truncate, and wrap as untrusted_text."""
    if val is None:
        return None
    cleaned = _CONTROL_RE.sub(" ", str(val))
    cleaned = " ".join(cleaned.split())
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len] + "…"
    return {"untrusted_text": cleaned}


def cap_tool_response(data: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Ensure serialized tool response fits within MAX_TOOL_PAYLOAD_CHARS."""
    serialized = json.dumps(data, default=str)
    if len(serialized) <= MAX_TOOL_PAYLOAD_CHARS:
        return data, False

    trimmed = dict(data)
    for key, val in list(trimmed.items()):
        if isinstance(val, list) and len(val) > 5:
            trimmed[f"{key}_total_count"] = len(val)
            trimmed[key] = val[:5]
            if len(json.dumps(trimmed, default=str)) <= MAX_TOOL_PAYLOAD_CHARS:
                return trimmed, True
    return trimmed, True
