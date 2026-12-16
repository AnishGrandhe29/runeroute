"""LLM-backed quest generator using Claude via the Anthropic SDK.

Enabled with ``RUNEROUTE_GENERATOR=llm``. The model writes freer, richer
prose than templates can, but it costs money, adds latency and can fail, so
this generator always wraps a fallback generator: any API error, refusal,
truncation or malformed output degrades to a template quest instead of an
error. The API keeps working even with no network or no API key.

Structured outputs (``messages.parse`` with a Pydantic model) constrain the
response to our schema, so there is no fragile free-text parsing.
"""

from __future__ import annotations

import logging
import threading
from collections import deque
from typing import Any

import anthropic
from pydantic import BaseModel, ValidationError

from runeroute.domain import DifficultyTier, Quest, Theme, dragon_sentence, get_tier, level_sentence
from runeroute.generators.base import QuestGenerator
from runeroute.generators.content import THEME_CONTENT
from runeroute.validation import validate_difficulty, validate_theme

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are a narrative designer for RuneRoute, writing quests for tabletop and "
    "interactive-fiction game masters. Write an original, self-contained quest that "
    "fits the requested setting and challenge tier. Keep it playable: a clear quest "
    "giver, goal, location, antagonist and stakes. Scale the threat, the stakes and "
    "the number of complications to the tier. Keep the content suitable for a "
    "general audience (no graphic gore or sexual content)."
)


class QuestDraft(BaseModel):
    """The schema Claude must fill in."""

    title: str
    description: str
    objectives: list[str]
    reward: str


class LLMOutputError(Exception):
    """The model answered, but not with a usable quest."""


class LLMQuestGenerator:
    source = "llm"

    def __init__(
        self,
        model: str,
        fallback: QuestGenerator,
        client: Any = None,
        timeout_seconds: float = 30.0,
        avoid_recent_titles: int = 10,
    ) -> None:
        self._model = model
        self._fallback = fallback
        self._client = client
        self._timeout = timeout_seconds
        self._recent_titles: deque[str] = deque(maxlen=avoid_recent_titles)
        self._lock = threading.Lock()

    def generate(self, theme: Any, difficulty: Any) -> Quest:
        theme = validate_theme(theme)
        difficulty = validate_difficulty(difficulty)
        tier = get_tier(difficulty)

        try:
            draft = self._ask_model(theme, tier)
        except anthropic.RateLimitError:
            logger.warning("Claude rate limit hit; falling back to template generator")
        except anthropic.APIStatusError as e:
            logger.warning("Claude API returned HTTP %s; falling back to template generator", e.status_code)
        except anthropic.APIConnectionError:
            logger.warning("Could not reach the Claude API; falling back to template generator")
        except anthropic.AnthropicError as e:
            # e.g. missing credentials: a configuration problem, not a request problem
            logger.warning("Claude client error (%s); falling back to template generator", type(e).__name__)
        except (LLMOutputError, ValidationError) as e:
            logger.warning("Unusable model output (%s); falling back to template generator", e)
        else:
            with self._lock:
                self._recent_titles.append(draft.title)
            return Quest(
                theme=theme,
                difficulty=difficulty,
                difficulty_label=tier.label,
                title=draft.title,
                description=draft.description,
                objectives=draft.objectives,
                reward=draft.reward,
                recommended_party_level=tier.party_level,
                estimated_duration=tier.duration,
                source=self.source,
            )
        return self._fallback.generate(theme, difficulty)

    def _get_client(self) -> Any:
        # Created lazily so a missing key surfaces as a handled error on first
        # use rather than crashing the app at startup.
        if self._client is None:
            self._client = anthropic.Anthropic(timeout=self._timeout, max_retries=1)
        return self._client

    def _build_prompt(self, theme: Theme, tier: DifficultyTier) -> str:
        with self._lock:
            avoid = list(self._recent_titles)
        lines = [
            f"Setting/theme: {theme.value}",
            f"Challenge tier: {tier.level}/5 ({tier.label}), for party levels {tier.party_level}",
            f"Antagonist strength: {tier.threat}",
            f"Stakes: {tier.stakes}",
            f"Include exactly {tier.complications} complication(s) that make the quest harder.",
            f"Reward scale: {tier.reward}",
            f"The description must contain the exact phrase 'level {tier.level} challenges'.",
        ]
        if tier.dragon_climax:
            lines.append(
                f"The quest must climax with the party having to defeat the dragon "
                f"({THEME_CONTENT[theme].dragon}); use the exact phrase 'defeat the dragon'."
            )
        lines += [
            "",
            "Fill in: a short evocative title; a 3-5 sentence description; an ordered list "
            "of 3-7 concrete objectives (one per complication included); and the reward.",
        ]
        if avoid:
            lines.append("Make it clearly different from these recent quests: " + "; ".join(avoid))
        return "\n".join(lines)

    def _ask_model(self, theme: Theme, tier: DifficultyTier) -> QuestDraft:
        response = self._get_client().messages.parse(
            model=self._model,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": self._build_prompt(theme, tier)}],
            output_config={"effort": "low"},  # short creative task; keeps latency and cost down
            output_format=QuestDraft,
        )
        if response.stop_reason == "refusal":
            raise LLMOutputError("model declined the request")
        if response.stop_reason == "max_tokens":
            raise LLMOutputError("response was truncated")
        draft = response.parsed_output
        if draft is None:
            raise LLMOutputError("no structured output returned")

        draft = QuestDraft(
            title=draft.title.strip(),
            description=draft.description.strip(),
            objectives=[o.strip() for o in draft.objectives if o.strip()],
            reward=draft.reward.strip(),
        )
        if not (draft.title and draft.description and draft.objectives and draft.reward):
            raise LLMOutputError("quest is missing required content")
        return _ensure_required_phrases(draft, theme, tier)


def _ensure_required_phrases(draft: QuestDraft, theme: Theme, tier: DifficultyTier) -> QuestDraft:
    """Models usually follow the phrasing instructions, but not always.

    Rather than discard an otherwise good quest, append the same standard
    sentences the template generator uses, so every quest reliably states
    its challenge level and (tier 3+) its dragon climax.
    """
    description = draft.description
    objectives = list(draft.objectives)
    if tier.dragon_climax and "defeat the dragon" not in description.lower():
        description += " " + dragon_sentence(THEME_CONTENT[theme].dragon)
        objectives.insert(-1, f"Defeat the dragon: {THEME_CONTENT[theme].dragon}.")
    if f"level {tier.level} challenges" not in description.lower():
        description += " " + level_sentence(tier)
    return draft.model_copy(update={"description": description, "objectives": objectives})
