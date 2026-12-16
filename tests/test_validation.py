import pytest

from runeroute.domain import Theme
from runeroute.validation import QuestValidationError, validate_difficulty, validate_theme


class TestValidateTheme:
    @pytest.mark.parametrize("raw", ["forest", "FOREST", "  Forest  ", Theme.FOREST])
    def test_accepts_known_theme_case_and_whitespace_insensitive(self, raw):
        assert validate_theme(raw) is Theme.FOREST

    @pytest.mark.parametrize(
        "raw, fragment",
        [
            (None, "required"),
            ("", "cannot be empty"),
            ("   ", "cannot be empty"),
            ("space", "Unknown theme 'space'"),
            (42, "must be text"),
            (["forest"], "must be text"),
        ],
    )
    def test_rejects_invalid_theme_with_friendly_message(self, raw, fragment):
        with pytest.raises(QuestValidationError) as exc:
            validate_theme(raw)
        assert exc.value.field == "theme"
        assert fragment in exc.value.message
        assert "forest" in exc.value.message  # always lists the valid options

    def test_long_unknown_theme_is_truncated_in_message(self):
        with pytest.raises(QuestValidationError) as exc:
            validate_theme("x" * 500)
        assert "x" * 41 not in exc.value.message


class TestValidateDifficulty:
    @pytest.mark.parametrize("raw, expected", [(1, 1), (5, 5), ("3", 3), (" 2 ", 2)])
    def test_accepts_whole_numbers_in_range(self, raw, expected):
        assert validate_difficulty(raw) == expected

    @pytest.mark.parametrize(
        "raw, fragment",
        [
            (None, "required"),
            ("", "required"),
            (0, "out of range"),
            (6, "out of range"),
            (-1, "out of range"),
            ("10", "out of range"),
            (2.5, "whole number"),
            (3.0, "whole number"),
            ("three", "whole number"),
            (True, "whole number"),
            ([3], "whole number"),
        ],
    )
    def test_rejects_invalid_difficulty_with_friendly_message(self, raw, fragment):
        with pytest.raises(QuestValidationError) as exc:
            validate_difficulty(raw)
        assert exc.value.field == "difficulty"
        assert fragment in exc.value.message
