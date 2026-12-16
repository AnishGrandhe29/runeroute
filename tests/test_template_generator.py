import random

import pytest

from runeroute.domain import DIFFICULTY_TIERS, Theme
from runeroute.generators.content import THEME_CONTENT
from runeroute.generators.template import TemplateQuestGenerator
from runeroute.validation import QuestValidationError


@pytest.fixture
def generator():
    return TemplateQuestGenerator(rng=random.Random(1234))


@pytest.mark.parametrize("theme", list(Theme))
@pytest.mark.parametrize("difficulty", range(1, 6))
def test_generates_complete_quest_for_every_theme_and_tier(generator, theme, difficulty):
    quest = generator.generate(theme.value, difficulty)

    assert quest.theme is theme
    assert quest.difficulty == difficulty
    assert quest.difficulty_label == DIFFICULTY_TIERS[difficulty].label
    assert quest.title.startswith("The ")
    assert quest.description and quest.reward and quest.objectives
    assert quest.source == "template"


def test_description_uses_fragments_from_the_requested_theme(generator):
    quest = generator.generate("haunted", 3)
    content = THEME_CONTENT[Theme.HAUNTED]
    assert any(loc in quest.description for loc in content.locations)
    assert not any(loc in quest.description for loc in THEME_CONTENT[Theme.DESERT].locations)


def test_difficulty_scales_number_of_complications(generator):
    for level, tier in DIFFICULTY_TIERS.items():
        quest = generator.generate("forest", level)
        complication_steps = [o for o in quest.objectives if o.startswith("Overcome the complication")]
        assert len(complication_steps) == tier.complications
        assert tier.threat in quest.description
        assert tier.stakes in quest.description


def test_quests_are_unique_across_many_generations(generator):
    quests = [generator.generate("desert", 3) for _ in range(300)]
    assert len({q.description + q.title for q in quests}) == 300
    assert len({q.id for q in quests}) == 300


def test_same_seed_is_deterministic():
    a = TemplateQuestGenerator(rng=random.Random(7)).generate("coastal", 4)
    b = TemplateQuestGenerator(rng=random.Random(7)).generate("coastal", 4)
    assert (a.title, a.description) == (b.title, b.description)


def test_does_not_crash_when_uniqueness_attempts_are_exhausted():
    # A generator that can only ever produce one combination must still answer.
    class FixedRandom(random.Random):
        def randrange(self, *args, **kwargs):
            return 0

        def sample(self, population, k, **kwargs):
            return list(population)[:k]

    gen = TemplateQuestGenerator(rng=FixedRandom(), max_attempts=3)
    first = gen.generate("frozen", 2)
    second = gen.generate("frozen", 2)
    assert first.id != second.id


@pytest.mark.parametrize("theme, difficulty", [("", 3), ("lava", 3), ("forest", 0), ("forest", None)])
def test_rejects_invalid_input_when_called_directly(generator, theme, difficulty):
    with pytest.raises(QuestValidationError):
        generator.generate(theme, difficulty)


def test_forest_level_3_mentions_dragon_and_level_challenges(generator):
    # Acceptance check from the brief: theme 'forest', difficulty 3.
    for _ in range(20):  # every forest/3 quest, not just a lucky one
        description = generator.generate("forest", 3).description
        assert "defeat the dragon" in description
        assert "level 3 challenges" in description


@pytest.mark.parametrize("theme", list(Theme))
@pytest.mark.parametrize("difficulty", range(1, 6))
def test_level_phrase_always_present_and_dragon_only_from_tier_3(generator, theme, difficulty):
    quest = generator.generate(theme, difficulty)
    assert f"level {difficulty} challenges" in quest.description
    assert ("defeat the dragon" in quest.description) == (difficulty >= 3)
    assert any(o.startswith("Defeat the dragon") for o in quest.objectives) == (difficulty >= 3)
