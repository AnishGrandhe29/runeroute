"""Quest generator backed by Claude via the Anthropic SDK.

Enabled with ``RUNEROUTE_GENERATOR=claude``. Structured outputs
(``messages.parse`` with a Pydantic model) constrain the response to our
schema, so there is no fragile free-text parsing. Shared behaviour
(validation, prompt, fallback) lives in ``llm_base``.
"""

from __future__ import annotations

from typing import Any

import anthropic

from runeroute.generators.base import QuestGenerator
from runeroute.generators.llm_base import SYSTEM_PROMPT, BaseLLMQuestGenerator, LLMOutputError, QuestDraft


class ClaudeQuestGenerator(BaseLLMQuestGenerator):
    source = "claude"
    recoverable_errors = (anthropic.AnthropicError,)

    def __init__(self, model: str, fallback: QuestGenerator, client: Any = None, timeout_seconds: float = 30.0, **kwargs: Any) -> None:
        super().__init__(model, fallback, **kwargs)
        self._client = client
        self._timeout = timeout_seconds

    def _get_client(self) -> Any:
        # Created lazily so a missing key surfaces as a handled error on first
        # use rather than crashing the app at startup. The SDK reads
        # ANTHROPIC_API_KEY from the environment itself.
        if self._client is None:
            self._client = anthropic.Anthropic(timeout=self._timeout, max_retries=1)
        return self._client

    def _request_draft(self, prompt: str) -> QuestDraft:
        response = self._get_client().messages.parse(
            model=self._model,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
            output_config={"effort": "low"},  # short creative task; keeps latency and cost down
            output_format=QuestDraft,
        )
        if response.stop_reason == "refusal":
            raise LLMOutputError("model declined the request")
        if response.stop_reason == "max_tokens":
            raise LLMOutputError("response was truncated")
        if response.parsed_output is None:
            raise LLMOutputError("no structured output returned")
        return response.parsed_output

    def _describe_error(self, error: Exception) -> str:
        if isinstance(error, anthropic.RateLimitError):
            return "rate limit hit"
        if isinstance(error, anthropic.APIStatusError):
            return f"API returned HTTP {error.status_code}"
        if isinstance(error, anthropic.APIConnectionError):
            return "could not reach the Claude API"
        return super()._describe_error(error)
