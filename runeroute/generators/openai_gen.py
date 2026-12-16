"""Quest generator backed by OpenAI via the ``openai`` SDK.

Enabled with ``RUNEROUTE_GENERATOR=openai``. Uses the Responses API's
``parse`` helper with a Pydantic ``text_format``, OpenAI's equivalent of
structured outputs, so the reply arrives already validated as
``QuestDraft``. Shared behaviour (validation, prompt, fallback) lives in
``llm_base``.

(Named ``openai_gen`` rather than ``openai`` so it can't shadow the SDK
package on import.)
"""

from __future__ import annotations

from typing import Any

import openai

from runeroute.generators.base import QuestGenerator
from runeroute.generators.llm_base import SYSTEM_PROMPT, BaseLLMQuestGenerator, LLMOutputError, QuestDraft


class OpenAIQuestGenerator(BaseLLMQuestGenerator):
    source = "openai"
    # OpenAIError also covers a missing OPENAI_API_KEY, raised when the client is built.
    recoverable_errors = (openai.OpenAIError,)

    def __init__(self, model: str, fallback: QuestGenerator, client: Any = None, timeout_seconds: float = 30.0, **kwargs: Any) -> None:
        super().__init__(model, fallback, **kwargs)
        self._client = client
        self._timeout = timeout_seconds

    def _get_client(self) -> Any:
        # Created lazily so a missing key surfaces as a handled error on first
        # use. The SDK reads OPENAI_API_KEY from the environment itself.
        if self._client is None:
            self._client = openai.OpenAI(timeout=self._timeout, max_retries=1)
        return self._client

    def _request_draft(self, prompt: str) -> QuestDraft:
        response = self._get_client().responses.parse(
            model=self._model,
            instructions=SYSTEM_PROMPT,
            input=prompt,
            text_format=QuestDraft,
        )
        if response.status == "incomplete":
            reason = getattr(response.incomplete_details, "reason", None) or "unknown reason"
            raise LLMOutputError(f"response was incomplete ({reason})")
        if response.output_parsed is None:
            # The model refused, or returned no structured content.
            raise LLMOutputError("no structured output returned")
        return response.output_parsed

    def _describe_error(self, error: Exception) -> str:
        if isinstance(error, openai.RateLimitError):
            return "rate limit or quota exceeded"
        if isinstance(error, openai.APIStatusError):
            return f"API returned HTTP {error.status_code}"
        if isinstance(error, openai.APIConnectionError):
            return "could not reach the OpenAI API"
        if type(error) is openai.OpenAIError:
            return f"client error: {error}"  # e.g. missing OPENAI_API_KEY; message contains no secret
        return super()._describe_error(error)
