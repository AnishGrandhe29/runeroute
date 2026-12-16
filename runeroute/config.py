"""Runtime settings, read once from environment variables.

Secrets (the Anthropic API key) are never stored here: the Anthropic SDK
reads ``ANTHROPIC_API_KEY`` from the environment itself, so the key never
passes through application code, logs or responses.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass

logger = logging.getLogger(__name__)

GENERATOR_TEMPLATE = "template"
GENERATOR_CLAUDE = "claude"
GENERATORS = (GENERATOR_TEMPLATE, GENERATOR_CLAUDE)
# "llm" was the original name for the Claude generator; keep accepting it.
GENERATOR_ALIASES = {"llm": GENERATOR_CLAUDE}
DEFAULT_LLM_MODEL = "claude-opus-5-5"
DEFAULT_HISTORY_CAPACITY = 100


@dataclass(frozen=True)
class Settings:
    generator: str = GENERATOR_TEMPLATE
    llm_model: str = DEFAULT_LLM_MODEL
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
            llm_model=os.getenv("RUNEROUTE_LLM_MODEL", DEFAULT_LLM_MODEL).strip() or DEFAULT_LLM_MODEL,
            history_capacity=_int_env("RUNEROUTE_HISTORY_CAPACITY", DEFAULT_HISTORY_CAPACITY, minimum=5),
        )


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
