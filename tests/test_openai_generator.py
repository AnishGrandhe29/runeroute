"""OpenAI generator tests use a fake client: no network, no API key, no cost."""

import random
from types import SimpleNamespace

import httpx
import openai
import pytest

from runeroute.generators.llm_base import QuestDraft
from runeroute.generators.openai_gen import OpenAIQuestGenerator
from runeroute.generators.template import TemplateQuestGenerator
from runeroute.validation import QuestValidationError

GOOD_DRAFT = QuestDraft(
    title="The Lantern of Mirelight",
    description="A will-o'-wisp has stolen the village lantern.",
    objectives=["Find the wisp", "Bargain or fight", "Return the lantern"],
    reward="Fifty gold crowns.",
)


class FakeResponses:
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
    return SimpleNamespace(responses=FakeResponses(**kwargs))


def make_generator(client):
    return OpenAIQuestGenerator(model="test-model", fallback=TemplateQuestGenerator(rng=random.Random(1)), client=client)


def response(parsed=GOOD_DRAFT, status="completed", reason=None):
    return SimpleNamespace(
        status=status,
        incomplete_details=SimpleNamespace(reason=reason) if reason else None,
        output_parsed=parsed,
    )


def test_uses_model_output_and_requests_structured_output():
    client = fake_client(response=response())
    quest = make_generator(client).generate("forest", 2)

    assert quest.source == "openai"
    assert quest.title == GOOD_DRAFT.title
    assert quest.difficulty_label == "Adept"
    call = client.responses.calls[0]
    assert call["model"] == "test-model"
    assert call["text_format"] is QuestDraft
    assert "forest" in call["input"] and "'level 2 challenges'" in call["input"]


def test_appends_required_phrases_when_model_omits_them():
    quest = make_generator(fake_client(response=response())).generate("forest", 3)
    assert "defeat the dragon" in quest.description
    assert "level 3 challenges" in quest.description


_request = httpx.Request("POST", "https://api.openai.com/v1/responses")


@pytest.mark.parametrize(
    "error",
    [
        openai.APIConnectionError(request=_request),
        openai.RateLimitError("quota", response=httpx.Response(429, request=_request), body=None),
        openai.NotFoundError("no such model", response=httpx.Response(404, request=_request), body=None),
        openai.InternalServerError("boom", response=httpx.Response(500, request=_request), body=None),
    ],
)
def test_falls_back_to_template_on_api_errors(error):
    assert make_generator(fake_client(error=error)).generate("haunted", 3).source == "template"


@pytest.mark.parametrize(
    "resp",
    [
        response(status="incomplete", reason="max_output_tokens"),
        response(status="incomplete", reason="content_filter"),
        response(parsed=None),  # refusal or empty output
        response(parsed=QuestDraft(title="t", description=" ", objectives=["o"], reward="r")),
    ],
)
def test_falls_back_to_template_on_unusable_output(resp):
    assert make_generator(fake_client(response=resp)).generate("desert", 5).source == "template"


def test_missing_api_key_falls_back_instead_of_crashing(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_ADMIN_KEY", raising=False)
    gen = OpenAIQuestGenerator(model="test-model", fallback=TemplateQuestGenerator())
    assert gen.generate("frozen", 2).source == "template"


def test_validates_input_before_calling_the_model():
    client = fake_client(response=response())
    with pytest.raises(QuestValidationError):
        make_generator(client).generate("lava", 3)
    assert client.responses.calls == []
