"""HTTP request/response shapes.

Request fields are typed ``Any`` on purpose: if Pydantic type-checked them
first, a bad value would produce Pydantic's generic wording ("Input should be
a valid integer"). Instead every value reaches our own validators, which give
one consistent, user-friendly message per field.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from runeroute.domain import Quest, Theme
from runeroute.validation import REQUIRED, QuestValidationError, validate_difficulty, validate_theme

INVALID_INPUT_PREFIX = "Invalid input."


class RequestInvalid(Exception):
    """One or more request fields failed validation (maps to HTTP 400)."""

    def __init__(self, fields: dict[str, str], message: str | None = None) -> None:
        self.fields = fields
        self.message = message or f"{INVALID_INPUT_PREFIX} " + " ".join(fields.values())
        super().__init__(self.message)


class QuestRequest(BaseModel):
    theme: Any = Field(default=None, json_schema_extra={"type": "string", "enum": Theme.values()}, examples=["forest"])
    difficulty: Any = Field(default=None, json_schema_extra={"type": "integer", "minimum": 1, "maximum": 5}, examples=[3])

    def validated(self) -> tuple[Theme, int]:
        """Validate every field, reporting all problems at once rather than the first."""
        errors: list[QuestValidationError] = []
        theme = difficulty = None
        try:
            theme = validate_theme(self.theme)
        except QuestValidationError as e:
            errors.append(e)
        try:
            difficulty = validate_difficulty(self.difficulty)
        except QuestValidationError as e:
            errors.append(e)
        if not errors:
            return theme, difficulty  # type: ignore[return-value]

        fields = {e.field: e.message for e in errors}
        if len(errors) == 2 and all(e.code == REQUIRED for e in errors):
            raise RequestInvalid(fields, f"{INVALID_INPUT_PREFIX} Both theme and difficulty are required.")
        raise RequestInvalid(fields)


class DifficultyInfo(BaseModel):
    level: int
    label: str
    recommended_party_level: str


class OptionsResponse(BaseModel):
    themes: list[str]
    difficulties: list[DifficultyInfo]


class RecentQuestsResponse(BaseModel):
    count: int
    quests: list[Quest]


class ErrorBody(BaseModel):
    code: str
    message: str
    fields: dict[str, str] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    error: ErrorBody
