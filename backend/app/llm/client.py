"""Centralized OpenAI client wrapper for LedgerPilot."""
from __future__ import annotations

import logging
from typing import Any

from openai import APIConnectionError, APIStatusError, APITimeoutError, OpenAI, RateLimitError

from app.config import get_settings
from app.errors import LLMNotConfiguredError, LLMRateLimitedError, LLMUnavailableError

logger = logging.getLogger(__name__)


class LLMClient:
    """Thin wrapper around the OpenAI Chat Completions API."""

    def __init__(self) -> None:
        settings = get_settings()
        if not settings.assistant_configured:
            raise LLMNotConfiguredError()
        self.model = settings.OPENAI_MODEL
        self.client = OpenAI(
            api_key=settings.OPENAI_API_KEY,
            timeout=settings.OPENAI_TIMEOUT_SECONDS,
            max_retries=settings.OPENAI_MAX_RETRIES,
        )

    def chat_completion(
        self,
        *,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        response_format: dict[str, Any] | None = None,
    ) -> Any:
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.1,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"
        if response_format:
            kwargs["response_format"] = response_format

        try:
            return self.client.chat.completions.create(**kwargs)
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
