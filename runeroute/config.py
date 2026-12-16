"""Runtime settings, read once from environment variables.

Secrets (API keys) are never stored here: each provider SDK reads its own
key (``ANTHROPIC_API_KEY``, ``GEMINI_API_KEY``, ``OPENAI_API_KEY``) from the
environment, so keys
never pass through application code, logs or responses.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass

logger = logging.getLogger(__name__)

GENERATOR_TEMPLATE = "template"
GENERATOR_CLAUDE = "claude"
GENERATOR_GEMINI = "gemini"
GENERATOR_OPENAI = "openai"
GENERATORS = (GENERATOR_TEMPLATE, GENERATOR_CLAUDE, GENERATOR_GEMINI, GENERATOR_OPENAI)
# "llm" was the original name for the Claude generator; keep accepting it.
GENERATOR_ALIASES = {"llm": GENERATOR_CLAUDE}
DEFAULT_CLAUDE_MODEL = "claude-opus-5-5"
# Google's alias for its current Flash model, so the default doesn't go stale.
DEFAULT_GEMINI_MODEL = "gemini-flash-latest"
# OpenAI's cost-efficient tier; override with RUNEROUTE_OPENAI_MODEL.
DEFAULT_OPENAI_MODEL = "gpt-5.6-luna"
DEFAULT_HISTORY_CAPACITY = 100


@dataclass(frozen=True)
class Settings:
    generator: str = GENERATOR_TEMPLATE
    claude_model: str = DEFAULT_CLAUDE_MODEL
    gemini_model: str = DEFAULT_GEMINI_MODEL
    openai_model: str = DEFAULT_OPENAI_MODEL
    history_capacity: int = DEFAULT_HISTORY_CAPACITY

    @classmethod
    def from_env(cls) -> Settings:
        generator = os.getenv("RUNEROUTE_GENERATOR", GENERATOR_TEMPLATE).strip().lower()
        generator = GENERATOR_ALIASES.get(generator, generator)
        if generator not in GENERATORS:
            logger.warning("Unknown RUNEROUTE_GENERATOR=%r; using %r", generator, GENERATOR_TEMPLATE)
            generator = GENERATOR_TEMPLATE

        return cls(
            generator=generator,
            # RUNEROUTE_LLM_MODEL is the original (Claude-only) name, still honoured.
            claude_model=_str_env("RUNEROUTE_CLAUDE_MODEL", _str_env("RUNEROUTE_LLM_MODEL", DEFAULT_CLAUDE_MODEL)),
            gemini_model=_str_env("RUNEROUTE_GEMINI_MODEL", DEFAULT_GEMINI_MODEL),
            openai_model=_str_env("RUNEROUTE_OPENAI_MODEL", DEFAULT_OPENAI_MODEL),
            history_capacity=_int_env("RUNEROUTE_HISTORY_CAPACITY", DEFAULT_HISTORY_CAPACITY, minimum=5),
        )


def _str_env(name: str, default: str) -> str:
    return (os.getenv(name) or "").strip() or default


def _int_env(name: str, default: int, minimum: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        logger.warning("%s=%r is not an integer; using %d", name, raw, default)
        return default
    if value < minimum:
        logger.warning("%s=%d is below the minimum %d; using %d", name, value, minimum, minimum)
        return minimum
    return value
