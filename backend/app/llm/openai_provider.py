"""AsyncOpenAI implementation of LLMProvider."""
from __future__ import annotations

import logging
from typing import Any

from openai import APIConnectionError, APIStatusError, APITimeoutError, AsyncOpenAI, RateLimitError

from app.config import get_settings
from app.errors import LLMNotConfiguredError, LLMRateLimitedError, LLMUnavailableError
from app.llm.provider import ProviderResponse, ProviderToolCall

logger = logging.getLogger(__name__)


class OpenAIProvider:
    """Async OpenAI Chat Completions provider with strict tool & structured-output support."""

    def __init__(self) -> None:
        settings = get_settings()
        if not settings.assistant_configured:
            raise LLMNotConfiguredError()
        self.model = settings.OPENAI_MODEL
        self.client = AsyncOpenAI(
            api_key=settings.OPENAI_API_KEY,
            timeout=settings.OPENAI_TIMEOUT_SECONDS,
            max_retries=settings.OPENAI_MAX_RETRIES,
        )

    async def create(
        self,
        *,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        final_schema: dict[str, Any] | None = None,
    ) -> ProviderResponse:
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.1,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"
        elif final_schema:
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "structured_answer",
                    "strict": True,
                    "schema": final_schema,
                },
            }

        try:
            resp = await self.client.chat.completions.create(**kwargs)
        except RateLimitError as exc:
            logger.warning("OpenAI rate limit hit: %s", exc)
            raise LLMRateLimitedError() from exc
        except (APIConnectionError, APITimeoutError) as exc:
            logger.error("OpenAI connection/timeout error: %s", exc)
            raise LLMUnavailableError("Unable to reach OpenAI service") from exc
        except APIStatusError as exc:
            logger.error("OpenAI API error status=%s: %s", exc.status_code, exc.message)
            raise LLMUnavailableError(f"OpenAI API error (HTTP {exc.status_code})") from exc
        except Exception as exc:
            logger.error("Unexpected OpenAI error: %s", exc)
            raise LLMUnavailableError("Unexpected error communicating with LLM") from exc

        msg = resp.choices[0].message
        tool_calls = [
            ProviderToolCall(
                id=tc.id,
                name=tc.function.name,
                arguments_json=tc.function.arguments or "{}",
            )
            for tc in (getattr(msg, "tool_calls", None) or [])
        ]
        usage = getattr(resp, "usage", None)
        return ProviderResponse(
            content=msg.content,
            tool_calls=tool_calls,
            prompt_tokens=getattr(usage, "prompt_tokens", None) if usage else None,
            completion_tokens=getattr(usage, "completion_tokens", None) if usage else None,
        )
