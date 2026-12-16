"""The contract every quest generator implements."""

from __future__ import annotations

from typing import Any, Protocol

from runeroute.domain import Quest


class QuestGenerator(Protocol):
    """Turns a (theme, difficulty) request into a Quest.

    Implementations must validate their inputs (raising
    ``QuestValidationError``) so they are safe to call directly, not only
    through the API.
    """

    def generate(self, theme: Any, difficulty: Any) -> Quest: ...
