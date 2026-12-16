"""The prompt and request-steering logic shared by every LLM provider."""

import random

import pytest

from runeroute.domain import Theme, get_tier
from runeroute.generators.content import THEME_CONTENT
from runeroute.generators.llm_base import QUEST_ARCHETYPES, SYSTEM_PROMPT, BaseLLMQuestGenerator, QuestDraft, build_prompt
from runeroute.generators.template import TemplateQuestGenerator


def test_prompt_carries_theme_tone_tier_and_archetype():
    prompt = build_prompt(Theme.HAUNTED, get_tier(4), [], "an investigation or mystery")
    assert "Setting: haunted" in prompt
    assert THEME_CONTENT[Theme.HAUNTED].tone in prompt
    assert "Quest type: an investigation or mystery." in prompt
    assert "Challenge tier: 4 of 5 (Heroic)" in prompt
    assert "Complications: exactly 3" in prompt
    assert "Expected length of play: 3-5 sessions" in prompt


def test_tier_1_asks_for_no_complications():
    assert "Complications: none" in build_prompt(Theme.FOREST, get_tier(1), [], "a rescue")


@pytest.mark.parametrize("difficulty", range(1, 6))
def test_required_phrases_are_explained_and_dragon_only_from_tier_3(difficulty):
    prompt = build_prompt(Theme.DESERT, get_tier(difficulty), [], "a heist or retrieval")
    assert f"'level {difficulty} challenges'" in prompt
    assert ("'defeat the dragon'" in prompt) == (difficulty >= 3)
    assert "keep them exact" in prompt  # the reason is given, not just the rule


def test_recent_titles_are_listed_to_avoid_repetition():
    prompt = build_prompt(Theme.COASTAL, get_tier(2), ["The Drowned Bell", "Salt and Silver"], "a rescue")
    assert "The Drowned Bell; Salt and Silver" in prompt
    assert "No recent" not in build_prompt(Theme.COASTAL, get_tier(2), [], "a rescue")


def test_system_prompt_sets_quality_bar_and_content_limits():
    for expected in ("named quest giver", "motive", "starting with a verb", "general audience"):
        assert expected in SYSTEM_PROMPT


def test_schema_fields_carry_descriptions_for_the_model():
    schema = QuestDraft.model_json_schema()
    assert all(schema["properties"][f].get("description") for f in ("title", "description", "objectives", "reward"))


class _RecordingGenerator(BaseLLMQuestGenerator):
    source = "fake"

    def __init__(self, **kwargs):
        super().__init__(model="m", fallback=TemplateQuestGenerator(), **kwargs)
        self.prompts = []

    def _request_draft(self, prompt):
        self.prompts.append(prompt)
        return QuestDraft(title=f"Quest {len(self.prompts)}", description="d", objectives=["o"], reward="r")


def _archetype(prompt):
    return next(line for line in prompt.splitlines() if line.startswith("Quest type:"))


def test_archetype_varies_and_never_repeats_back_to_back():
    gen = _RecordingGenerator(rng=random.Random(3))
    for _ in range(40):
        gen.generate("forest", 2)
    archetypes = [_archetype(p) for p in gen.prompts]
    assert all(a != b for a, b in zip(archetypes, archetypes[1:]))
    assert len(set(archetypes)) >= len(QUEST_ARCHETYPES) - 2  # broad coverage, not one plot


def test_archetype_choice_is_deterministic_with_a_seed():
    a, b = _RecordingGenerator(rng=random.Random(9)), _RecordingGenerator(rng=random.Random(9))
    for gen in (a, b):
        gen.generate("frozen", 3)
        gen.generate("frozen", 3)
    assert a.prompts == b.prompts
