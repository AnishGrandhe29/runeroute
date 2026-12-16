"""Core domain types shared by generators, storage and the API.

Kept free of web/framework concerns so the generation logic can be used
directly as a library (e.g. from a CLI or a notebook).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


class Theme(str, Enum):
    """The predefined settings a quest can take place in."""

    FOREST = "forest"
    HAUNTED = "haunted"
    DESERT = "desert"
    COASTAL = "coastal"
    FROZEN = "frozen"

    @classmethod
    def values(cls) -> list[str]:
        return [t.value for t in cls]


MIN_DIFFICULTY = 1
MAX_DIFFICULTY = 5


@dataclass(frozen=True)
class DifficultyTier:
    """How a numeric difficulty translates into narrative scale."""

    level: int
    label: str
    party_level: str
    threat: str  # adjective phrase placed before the antagonist
    stakes: str
    complications: int  # how many complications the quest carries
    reward: str
    duration: str
    dragon_climax: bool  # from tier 3 up, the quest ends with a dragon fight


DIFFICULTY_TIERS: dict[int, DifficultyTier] = {
    1: DifficultyTier(1, "Novice", "1-3", "a lone, weakened", "Only a handful of locals are at risk.", 0, "a pouch of silver and a local's gratitude", "a single session", False),
    2: DifficultyTier(2, "Adept", "4-6", "a cunning", "A whole village will suffer if the party fails.", 1, "fifty gold crowns and a minor enchanted trinket", "1-2 sessions", False),
    3: DifficultyTier(3, "Veteran", "7-10", "a battle-hardened", "The fate of a region hangs in the balance.", 2, "a rare enchanted weapon and a noble's favour", "2-3 sessions", True),
    4: DifficultyTier(4, "Heroic", "11-15", "a dreaded, well-guarded", "A kingdom's survival depends on the outcome.", 3, "a hoard of gold, a title of nobility and an artefact of power", "3-5 sessions", True),
    5: DifficultyTier(5, "Legendary", "16-20", "an ancient, near-unstoppable", "Failure would unravel the world itself.", 4, "a legendary artefact and a place in the songs of ages", "a full campaign arc", True),
}


def get_tier(difficulty: int) -> DifficultyTier:
    return DIFFICULTY_TIERS[difficulty]


# Standard sentences every generator includes, so a quest always states its
# challenge level and, from tier 3 up, its dragon climax in the same words.
def level_sentence(tier: DifficultyTier) -> str:
    return f"This {tier.label} quest features level {tier.level} challenges."


def dragon_sentence(dragon: str) -> str:
    return f"At the climax, the party must defeat the dragon: {dragon}."


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Quest(BaseModel):
    """A generated quest, as stored and as returned by the API."""

    id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    theme: Theme
    difficulty: int = Field(ge=MIN_DIFFICULTY, le=MAX_DIFFICULTY)
    difficulty_label: str
    title: str
    description: str
    objectives: list[str]
    reward: str
    recommended_party_level: str
    estimated_duration: str
    source: str = Field(description="Which generator produced the quest: 'template', 'claude', 'gemini' or 'openai'.")
    created_at: datetime = Field(default_factory=_utcnow)
