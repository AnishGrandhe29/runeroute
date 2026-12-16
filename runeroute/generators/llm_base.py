"""Provider-agnostic machinery shared by every LLM-backed generator.

A provider subclass only has to answer one question: "given this prompt,
what quest draft did the model write?" Everything else (input validation,
prompt construction, required phrasing, recent-title tracking, turning a
draft into a ``Quest`` and falling back when the provider fails) lives here,
so Claude and Gemini behave identically apart from the API call itself.

The LLM generators always wrap a fallback generator: an API error, refusal,
truncation or malformed output degrades to a template quest instead of an
error response, so the API keeps working with no network or no API key.
"""

from __future__ import annotations

import logging
import threading
from abc import ABC, abstractmethod
from collections import deque
from typing import Any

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
    """The structured output schema every provider must fill in."""

    title: str
    description: str
    objectives: list[str]
    reward: str


class LLMOutputError(Exception):
    """The model answered, but not with a usable quest."""


class LLMUnavailableError(Exception):
    """The provider can't be used at all, e.g. no API key is configured."""


def build_prompt(theme: Theme, tier: DifficultyTier, avoid_titles: list[str]) -> str:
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
    if avoid_titles:
        lines.append("Make it clearly different from these recent quests: " + "; ".join(avoid_titles))
    return "\n".join(lines)


def finalize_draft(draft: QuestDraft, theme: Theme, tier: DifficultyTier) -> QuestDraft:
    """Clean up a model's draft and guarantee the required phrasing.

    Models usually follow the phrasing instructions, but not always. Rather
    than discard an otherwise good quest, append the same standard sentences
    the template generator uses, so every quest reliably states its
    challenge level and (tier 3+) its dragon climax.
    """
    title = draft.title.strip()
    description = draft.description.strip()
    objectives = [o.strip() for o in draft.objectives if o.strip()]
    reward = draft.reward.strip()
    if not (title and description and objectives and reward):
        raise LLMOutputError("quest is missing required content")

    dragon = THEME_CONTENT[theme].dragon
    if tier.dragon_climax and "defeat the dragon" not in description.lower():
        description += " " + dragon_sentence(dragon)
        objectives.insert(len(objectives) - 1, f"Defeat the dragon: {dragon}.")
    if f"level {tier.level} challenges" not in description.lower():
        description += " " + level_sentence(tier)
    return QuestDraft(title=title, description=description, objectives=objectives, reward=reward)


class BaseLLMQuestGenerator(ABC):
    source: str  # set by each provider, e.g. "claude"

    # Exceptions from the provider SDK that mean "this call failed, use the
    # fallback". Anything else is a bug and is allowed to surface.
    recoverable_errors: tuple[type[Exception], ...] = ()

    def __init__(self, model: str, fallback: QuestGenerator, avoid_recent_titles: int = 10) -> None:
        self._model = model
        self._fallback = fallback
        self._recent_titles: deque[str] = deque(maxlen=avoid_recent_titles)
        self._lock = threading.Lock()

    def generate(self, theme: Any, difficulty: Any) -> Quest:
        theme = validate_theme(theme)
        difficulty = validate_difficulty(difficulty)
        tier = get_tier(difficulty)

        with self._lock:
            avoid = list(self._recent_titles)
        try:
            draft = finalize_draft(self._request_draft(build_prompt(theme, tier, avoid)), theme, tier)
        except (LLMOutputError, LLMUnavailableError, ValidationError, *self.recoverable_errors) as e:
            logger.warning("%s generator failed (%s); falling back to template generator", self.source, self._describe_error(e))
            return self._fallback.generate(theme, difficulty)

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

    @abstractmethod
    def _request_draft(self, prompt: str) -> QuestDraft:
        """Send ``prompt`` (with ``SYSTEM_PROMPT``) to the model and return its draft.

        Raise ``LLMOutputError`` for refusals, truncation or missing output,
        and ``LLMUnavailableError`` if the provider can't be configured.
        """

    def _describe_error(self, error: Exception) -> str:
        """A short, log-safe description of why a call failed (never includes secrets)."""
        return f"{type(error).__name__}: {error}" if isinstance(error, (LLMOutputError, LLMUnavailableError)) else type(error).__name__
