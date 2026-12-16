"""Quest generator backed by Google Gemini via the ``google-genai`` SDK.

Enabled with ``RUNEROUTE_GENERATOR=gemini``. Gemini's JSON mode with a
response schema plays the same role as Claude's structured outputs: the
reply is parsed straight into ``QuestDraft``. Shared behaviour (validation,
prompt, fallback) lives in ``llm_base``.
"""

from __future__ import annotations

from typing import Any

import httpx
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from runeroute.generators.base import QuestGenerator
from runeroute.generators.llm_base import (
    SYSTEM_PROMPT,
    BaseLLMQuestGenerator,
    LLMOutputError,
    LLMUnavailableError,
    QuestDraft,
)

_OK_FINISH_REASONS = {None, types.FinishReason.STOP, types.FinishReason.FINISH_REASON_UNSPECIFIED}

# Unlike the Anthropic and OpenAI SDKs, google-genai doesn't wrap network
# failures in its own exception type, and depending on what is installed it
# sends requests through httpx or its fork httpx2, whose exception classes are
# distinct. Catch both so a dropped connection falls back instead of a 500.
_TRANSPORT_ERRORS: tuple[type[Exception], ...] = (httpx.TransportError,)
try:
    import httpx2

    _TRANSPORT_ERRORS += (httpx2.TransportError,)
except ImportError:  # pragma: no cover - httpx2 is optional
    pass


class GeminiQuestGenerator(BaseLLMQuestGenerator):
    source = "gemini"
    recoverable_errors = (genai_errors.APIError, *_TRANSPORT_ERRORS)

    def __init__(self, model: str, fallback: QuestGenerator, client: Any = None, timeout_seconds: float = 30.0, **kwargs: Any) -> None:
        super().__init__(model, fallback, **kwargs)
        self._client = client
        self._timeout = timeout_seconds

    def _get_client(self) -> Any:
        # Created lazily, like the Claude client. The SDK reads GEMINI_API_KEY
        # (or GOOGLE_API_KEY) from the environment and raises ValueError if
        # neither is set, which we turn into a handled "unavailable" error.
        if self._client is None:
            try:
                self._client = genai.Client(http_options=types.HttpOptions(timeout=int(self._timeout * 1000)))
            except ValueError as e:
                raise LLMUnavailableError("no Gemini API key configured (set GEMINI_API_KEY)") from e
        return self._client

    def _request_draft(self, prompt: str) -> QuestDraft:
        response = self._get_client().models.generate_content(
            model=self._model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
                response_schema=QuestDraft,
                # We pass no tools, so skip the SDK's function-calling loop.
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            ),
        )

        feedback = response.prompt_feedback
        if feedback is not None and feedback.block_reason:
            raise LLMOutputError(f"prompt was blocked ({feedback.block_reason})")
        if not response.candidates:
            raise LLMOutputError("no candidates returned")
        finish_reason = response.candidates[0].finish_reason
        if finish_reason == types.FinishReason.MAX_TOKENS:
            raise LLMOutputError("response was truncated")
        if finish_reason not in _OK_FINISH_REASONS:
            raise LLMOutputError(f"generation stopped early ({finish_reason})")

        if isinstance(response.parsed, QuestDraft):
            return response.parsed
        if not response.text:
            raise LLMOutputError("no structured output returned")
        return QuestDraft.model_validate_json(response.text)  # ValidationError -> fallback

    def _describe_error(self, error: Exception) -> str:
        if isinstance(error, genai_errors.APIError):
            return f"API returned HTTP {error.code}"
        if isinstance(error, _TRANSPORT_ERRORS):
            return "could not reach the Gemini API"
        return super()._describe_error(error)
