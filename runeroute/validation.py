"""Input validation for quest requests.

These are plain functions (no FastAPI/Pydantic dependency) so the same rules
protect both the HTTP layer and direct library calls to the generator.
Every failure raises ``QuestValidationError`` with a message that is safe and
friendly enough to show to an end user.
"""

from __future__ import annotations

from typing import Any

from runeroute.domain import MAX_DIFFICULTY, MIN_DIFFICULTY, Theme

_MAX_ECHO_LENGTH = 40  # never reflect arbitrarily long user input back


REQUIRED = "required"
INVALID = "invalid"


class QuestValidationError(ValueError):
    def __init__(self, field: str, message: str, code: str = INVALID) -> None:
        super().__init__(message)
        self.field = field
        self.message = message
        self.code = code  # REQUIRED (missing/blank) or INVALID (present but wrong)


def _echo(value: str) -> str:
    return value if len(value) <= _MAX_ECHO_LENGTH else value[:_MAX_ECHO_LENGTH] + "..."


def _theme_choices() -> str:
    return ", ".join(Theme.values())


def validate_theme(raw: Any) -> Theme:
    """Normalise a raw theme (case/whitespace-insensitive) into a ``Theme``."""
    if isinstance(raw, Theme):
        return raw
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        raise QuestValidationError("theme", f"Theme is required. Choose one of: {_theme_choices()}.", REQUIRED)
    if not isinstance(raw, str):
        raise QuestValidationError("theme", f"Theme must be text. Choose one of: {_theme_choices()}.")

    normalised = raw.strip().lower()
    try:
        return Theme(normalised)
    except ValueError:
        raise QuestValidationError(
            "theme", f"Unknown theme '{_echo(raw.strip())}'. Choose one of: {_theme_choices()}."
        ) from None


def validate_difficulty(raw: Any) -> int:
    """Accept an int (or a string of digits, e.g. from a form) between 1 and 5."""
    range_hint = f"between {MIN_DIFFICULTY} and {MAX_DIFFICULTY}"
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        raise QuestValidationError("difficulty", f"Difficulty is required. Use a whole number {range_hint}.", REQUIRED)

    # bool is a subclass of int in Python; `true` must not silently become 1.
    if isinstance(raw, bool):
        value = None
    elif isinstance(raw, int):
        value = raw
    elif isinstance(raw, str) and raw.strip().lstrip("+-").isdigit():
        value = int(raw.strip())
    else:
        value = None

    if value is None:
        raise QuestValidationError("difficulty", f"Difficulty must be a whole number {range_hint}.")
    if not MIN_DIFFICULTY <= value <= MAX_DIFFICULTY:
        raise QuestValidationError("difficulty", f"Difficulty {value} is out of range. Use a whole number {range_hint}.")
    return value
