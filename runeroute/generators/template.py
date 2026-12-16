"""Procedural quest generator: combinatorial templates, no external services.

This is the default generator. It is fast, free, works offline and, given a
seeded ``random.Random``, fully deterministic, which keeps tests reliable.
"""

from __future__ import annotations

import random
import threading
from typing import Any

from runeroute.domain import Quest, Theme, dragon_sentence, get_tier, level_sentence
from runeroute.generators.content import THEME_CONTENT
from runeroute.validation import validate_difficulty, validate_theme

# Combination of picked fragment indices; two quests with the same
# fingerprint would read identically.
Fingerprint = tuple[Theme, int, int, int, int, int, int, int, tuple[int, ...]]


class TemplateQuestGenerator:
    source = "template"

    def __init__(self, rng: random.Random | None = None, max_attempts: int = 50) -> None:
        self._rng = rng or random.Random()
        self._max_attempts = max_attempts
        self._seen: set[Fingerprint] = set()
        self._lock = threading.Lock()  # protects _rng and _seen across request threads

    def generate(self, theme: Any, difficulty: Any) -> Quest:
        theme = validate_theme(theme)
        difficulty = validate_difficulty(difficulty)

        with self._lock:
            fingerprint = self._pick_unique(theme, difficulty)
        return self._render(fingerprint)

    def _pick_unique(self, theme: Theme, difficulty: int) -> Fingerprint:
        """Pick fragment indices, retrying until the combination is new.

        The combination space is in the tens of thousands per theme/tier, so
        collisions are rare; ``max_attempts`` bounds the worst case. If every
        attempt collides the last pick is reused rather than failing the
        request: the quest still gets a fresh id and timestamp.
        """
        content = THEME_CONTENT[theme]
        tier = get_tier(difficulty)
        pick = lambda pool: self._rng.randrange(len(pool))  # noqa: E731

        for _ in range(self._max_attempts):
            fingerprint: Fingerprint = (
                theme,
                difficulty,
                pick(content.givers),
                pick(content.objectives),
                pick(content.locations),
                pick(content.antagonists),
                pick(content.title_adjectives),
                pick(content.title_nouns),
                tuple(sorted(self._rng.sample(range(len(content.complications)), tier.complications))),
            )
            if fingerprint not in self._seen:
                break
        self._seen.add(fingerprint)
        return fingerprint

    @staticmethod
    def _render(fingerprint: Fingerprint) -> Quest:
        theme, difficulty, giver_i, objective_i, location_i, antagonist_i, adj_i, noun_i, comp_is = fingerprint
        content = THEME_CONTENT[theme]
        tier = get_tier(difficulty)

        giver = content.givers[giver_i]
        objective = content.objectives[objective_i]
        location = content.locations[location_i]
        antagonist = content.antagonists[antagonist_i]
        complications = [content.complications[i] for i in comp_is]

        title = f"The {content.title_adjectives[adj_i]} {content.title_nouns[noun_i]}"
        threat = f"{tier.threat} {antagonist}"

        paragraphs = [
            f"{giver} asks the party to {objective} {location}.",
            f"Standing in the way is {threat}. {tier.stakes}",
        ]
        if complications:
            paragraphs.append("But nothing is simple: " + _join_clauses(complications) + ".")
        if tier.dragon_climax:
            paragraphs.append(dragon_sentence(content.dragon))
        paragraphs.append(level_sentence(tier))

        objectives = [
            f"Travel {location}.",
            f"Confront {threat}.",
            *(f"Overcome the complication: {c}." for c in complications),
            *([f"Defeat the dragon: {content.dragon}."] if tier.dragon_climax else []),
            f"{objective[0].upper()}{objective[1:]}.",
        ]

        return Quest(
            theme=theme,
            difficulty=difficulty,
            difficulty_label=tier.label,
            title=title,
            description=" ".join(paragraphs),
            objectives=objectives,
            reward=tier.reward[0].upper() + tier.reward[1:] + ".",
            recommended_party_level=tier.party_level,
            estimated_duration=tier.duration,
            source=TemplateQuestGenerator.source,
        )


def _join_clauses(items: list[str]) -> str:
    if len(items) == 1:
        return items[0]
    return "; ".join(items[:-1]) + "; and " + items[-1]
