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
import random
import threading
from abc import ABC, abstractmethod
from collections import deque
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from runeroute.domain import DifficultyTier, Quest, Theme, dragon_sentence, get_tier, level_sentence
from runeroute.generators.base import QuestGenerator
from runeroute.generators.content import THEME_CONTENT
from runeroute.validation import validate_difficulty, validate_theme

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are a senior narrative designer at RuneRoute, an interactive fiction studio. \
You write quests that game masters run at the table with little or no preparation, \
so every quest must be original, self-contained and immediately playable.

A strong quest has:
- A named quest giver with a personal reason for asking, not just a job posting.
- A specific, vivid location: one or two sensory details, not a generic "dark forest".
- An antagonist with a motive of their own, so the party can do more than fight.
- Stakes that are concrete and match the challenge tier.
- Complications that change how the quest plays (a rival, a betrayal, a ticking clock, \
an environmental hazard), not just more enemies.
- Objectives written as clear player actions in the order they are likely to happen, \
each starting with a verb.
- A reward that fits the tier and the setting, with at least one memorable, specific item or favour.

Style: concise, evocative prose in the second person plural or neutral narration. \
Avoid clichés such as "ancient evil awakens" or "a mysterious stranger", avoid \
repeating the theme name as an adjective, and avoid "The Quest of..." titles. \
Keep the content suitable for a general audience: peril and darkness are fine, \
graphic gore and sexual content are not.\
"""

# Each request is steered towards a randomly chosen quest shape. Without this,
# models drift towards the same "go and slay the monster" plot every time.
QUEST_ARCHETYPES = (
    "a rescue",
    "an investigation or mystery",
    "an escort or delivery under threat",
    "a heist or retrieval",
    "a diplomatic negotiation that could turn violent",
    "a hunt for a dangerous creature",
    "the defence of a place under siege",
    "an exploration of somewhere uncharted",
    "breaking or preventing a curse",
)


class QuestDraft(BaseModel):
    """The structured output schema every provider must fill in.

    Field descriptions are sent to the model as part of the JSON schema, so
    they double as per-field instructions.
    """

    title: str = Field(description="Evocative quest title of 2 to 6 words.")
    description: str = Field(
        description="3 to 5 sentences introducing the quest giver, the goal, the location, "
        "the antagonist, the stakes and any complications."
    )
    objectives: list[str] = Field(
        description="3 to 7 ordered objectives, each a single sentence starting with a verb."
    )
    reward: str = Field(description="One sentence describing the reward, scaled to the challenge tier.")


class LLMOutputError(Exception):
    """The model answered, but not with a usable quest."""


class LLMUnavailableError(Exception):
    """The provider can't be used at all, e.g. no API key is configured."""


def build_prompt(theme: Theme, tier: DifficultyTier, avoid_titles: list[str], archetype: str) -> str:
    """The per-request brief. Requirements the API contract depends on are
    stated with their reason, which models follow more reliably than bare rules."""
    content = THEME_CONTENT[theme]
    complications = (
        "none: keep the plot straightforward, suitable for new players"
        if tier.complications == 0
        else f"exactly {tier.complications}, each one changing how the quest plays"
    )
    lines = [
        "Write one quest from this brief.",
        "",
        f"Setting: {theme.value}. Tone: {content.tone}",
        f"Quest type: {archetype}.",
        f"Challenge tier: {tier.level} of 5 ({tier.label}), for characters of level {tier.party_level}.",
        f"Antagonist: {tier.threat} foe, so pitch their power to the tier.",
        f"Stakes: {tier.stakes}",
        f"Complications: {complications}.",
        f"Reward scale: {tier.reward}.",
        f"Expected length of play: {tier.duration}.",
        "",
        "Required wording (every RuneRoute quest states these in the same words, so keep them exact):",
        f"- The description must contain the exact phrase 'level {tier.level} challenges'.",
    ]
    if tier.dragon_climax:
        lines += [
            f"- The quest must build to a climax where the party has to defeat the dragon: {content.dragon}. "
            "Use the exact phrase 'defeat the dragon' in the description, and make defeating it "
            "the second-to-last objective.",
        ]
    if avoid_titles:
        lines += [
            "",
            "These quests were generated recently. Use a different title, quest giver, location "
            "and antagonist from all of them: " + "; ".join(avoid_titles),
        ]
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

    def __init__(
        self,
        model: str,
        fallback: QuestGenerator,
        avoid_recent_titles: int = 10,
        rng: random.Random | None = None,
    ) -> None:
        self._model = model
        self._fallback = fallback
        self._recent_titles: deque[str] = deque(maxlen=avoid_recent_titles)
        self._rng = rng or random.Random()
        self._last_archetype: str | None = None
        self._lock = threading.Lock()

    def generate(self, theme: Any, difficulty: Any) -> Quest:
        theme = validate_theme(theme)
        difficulty = validate_difficulty(difficulty)
        tier = get_tier(difficulty)

        with self._lock:
            avoid = list(self._recent_titles)
            archetype = self._next_archetype()
        try:
            draft = finalize_draft(self._request_draft(build_prompt(theme, tier, avoid, archetype)), theme, tier)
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

    def _next_archetype(self) -> str:
        """A random quest type, never the same twice in a row. Caller holds the lock."""
        choices = [a for a in QUEST_ARCHETYPES if a != self._last_archetype]
        self._last_archetype = self._rng.choice(choices)
        return self._last_archetype

    @abstractmethod
    def _request_draft(self, prompt: str) -> QuestDraft:
        """Send ``prompt`` (with ``SYSTEM_PROMPT``) to the model and return its draft.

        Raise ``LLMOutputError`` for refusals, truncation or missing output,
        and ``LLMUnavailableError`` if the provider can't be configured.
        """

    def _describe_error(self, error: Exception) -> str:
        """A short, log-safe description of why a call failed (never includes secrets)."""
        return f"{type(error).__name__}: {error}" if isinstance(error, (LLMOutputError, LLMUnavailableError)) else type(error).__name__
