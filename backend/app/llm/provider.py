"""LLM provider protocol for dependency injection and deterministic testing."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class ProviderToolCall:
    id: str
    name: str
    arguments_json: str


@dataclass(frozen=True)
class ProviderResponse:
    content: str | None = None
    tool_calls: list[ProviderToolCall] = field(default_factory=list)
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


class LLMProvider(Protocol):
    """Protocol implemented by OpenAIProvider and FakeLLMProvider in tests."""

    model: str

    async def create(
        self,
        *,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        final_schema: dict[str, Any] | None = None,
    ) -> ProviderResponse:
        ...
