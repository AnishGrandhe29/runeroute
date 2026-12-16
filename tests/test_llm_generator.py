"""LLM generator tests use a fake client: no network, no API key, no cost."""

import random
from types import SimpleNamespace

import anthropic
import httpx
import pytest

from runeroute.generators.llm import LLMQuestGenerator, QuestDraft
from runeroute.generators.template import TemplateQuestGenerator
from runeroute.validation import QuestValidationError

GOOD_DRAFT = QuestDraft(
    title="The Lantern of Mirelight",
    description="A will-o'-wisp has stolen the village lantern.",
    objectives=["Find the wisp", "Bargain or fight", "Return the lantern"],
    reward="Fifty gold crowns.",
)


class FakeMessages:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.calls = []

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return self.response


def fake_client(**kwargs):
    return SimpleNamespace(messages=FakeMessages(**kwargs))


def make_generator(client):
    return LLMQuestGenerator(model="test-model", fallback=TemplateQuestGenerator(rng=random.Random(1)), client=client)


def ok_response(draft=GOOD_DRAFT, stop_reason="end_turn"):
    return SimpleNamespace(stop_reason=stop_reason, parsed_output=draft)


def test_uses_model_output_and_adds_tier_metadata():
    client = fake_client(response=ok_response())
    quest = make_generator(client).generate("forest", 2)

    assert quest.source == "llm"
    assert quest.title == GOOD_DRAFT.title
    assert quest.difficulty_label == "Adept"
    call = client.messages.calls[0]
    assert call["model"] == "test-model"
    assert call["output_format"] is QuestDraft
    assert "forest" in call["messages"][0]["content"]
    assert "Include exactly 1 complication" in call["messages"][0]["content"]


def test_prompt_asks_to_avoid_recent_titles():
    client = fake_client(response=ok_response())
    gen = make_generator(client)
    gen.generate("forest", 1)
    gen.generate("forest", 1)
    assert GOOD_DRAFT.title in client.messages.calls[1]["messages"][0]["content"]


_request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")


@pytest.mark.parametrize(
    "error",
    [
        anthropic.APIConnectionError(request=_request),
        anthropic.RateLimitError("slow down", response=httpx.Response(429, request=_request), body=None),
        anthropic.InternalServerError("boom", response=httpx.Response(500, request=_request), body=None),
        anthropic.AnthropicError("no credentials"),
    ],
)
def test_falls_back_to_template_on_api_errors(error):
    quest = make_generator(fake_client(error=error)).generate("haunted", 3)
    assert quest.source == "template"
    assert quest.theme.value == "haunted"


@pytest.mark.parametrize(
    "response",
    [
        ok_response(stop_reason="refusal"),
        ok_response(stop_reason="max_tokens"),
        ok_response(draft=None),
        ok_response(draft=QuestDraft(title=" ", description="d", objectives=["o"], reward="r")),
        ok_response(draft=QuestDraft(title="t", description="d", objectives=["  "], reward="r")),
    ],
)
def test_falls_back_to_template_on_unusable_output(response):
    assert make_generator(fake_client(response=response)).generate("desert", 5).source == "template"


def test_validates_input_before_calling_the_model():
    client = fake_client(response=ok_response())
    with pytest.raises(QuestValidationError):
        make_generator(client).generate("", 3)
    assert client.messages.calls == []
