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
from runeroute.validation import QuestValidationError, validate_difficulty, validate_theme


class RequestInvalid(Exception):
    """One or more request fields failed validation (maps to HTTP 422)."""

    def __init__(self, fields: dict[str, str]) -> None:
        super().__init__("; ".join(fields.values()))
        self.fields = fields


class QuestRequest(BaseModel):
    theme: Any = Field(default=None, json_schema_extra={"type": "string", "enum": Theme.values()}, examples=["forest"])
    difficulty: Any = Field(default=None, json_schema_extra={"type": "integer", "minimum": 1, "maximum": 5}, examples=[3])

    def validated(self) -> tuple[Theme, int]:
        """Validate every field, reporting all problems at once rather than the first."""
        errors: dict[str, str] = {}
        theme = difficulty = None
        try:
            theme = validate_theme(self.theme)
        except QuestValidationError as e:
            errors[e.field] = e.message
        try:
            difficulty = validate_difficulty(self.difficulty)
        except QuestValidationError as e:
            errors[e.field] = e.message
        if errors:
            raise RequestInvalid(errors)
        return theme, difficulty  # type: ignore[return-value]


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
