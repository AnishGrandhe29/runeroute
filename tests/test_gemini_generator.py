"""Gemini generator tests use a fake client: no network, no API key, no cost."""

import random
from types import SimpleNamespace

import httpx
import httpx2
import pytest
from google.genai import errors as genai_errors
from google.genai import types

from runeroute.generators.gemini import GeminiQuestGenerator
from runeroute.generators.llm_base import QuestDraft
from runeroute.generators.template import TemplateQuestGenerator
from runeroute.validation import QuestValidationError

GOOD_DRAFT = QuestDraft(
    title="The Lantern of Mirelight",
    description="A will-o'-wisp has stolen the village lantern.",
    objectives=["Find the wisp", "Bargain or fight", "Return the lantern"],
    reward="Fifty gold crowns.",
)


class FakeModels:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.calls = []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return self.response


def fake_client(**kwargs):
    return SimpleNamespace(models=FakeModels(**kwargs))


def make_generator(client):
    return GeminiQuestGenerator(model="test-model", fallback=TemplateQuestGenerator(rng=random.Random(1)), client=client)


def response(parsed=GOOD_DRAFT, text=None, finish_reason=types.FinishReason.STOP, block_reason=None, candidates=True):
    return SimpleNamespace(
        parsed=parsed,
        text=text,
        prompt_feedback=SimpleNamespace(block_reason=block_reason) if block_reason else None,
        candidates=[SimpleNamespace(finish_reason=finish_reason)] if candidates else [],
    )


def test_uses_model_output_and_requests_json_schema():
    client = fake_client(response=response())
    quest = make_generator(client).generate("forest", 2)

    assert quest.source == "gemini"
    assert quest.title == GOOD_DRAFT.title
    assert quest.difficulty_label == "Adept"
    call = client.models.calls[0]
    assert call["model"] == "test-model"
    assert call["config"].response_mime_type == "application/json"
    assert call["config"].response_schema is QuestDraft
    assert call["config"].automatic_function_calling.disable is True
    assert "forest" in call["contents"] and "'level 2 challenges'" in call["contents"]


def test_parses_raw_json_text_when_sdk_did_not_parse():
    client = fake_client(response=response(parsed=None, text=GOOD_DRAFT.model_dump_json()))
    assert make_generator(client).generate("coastal", 1).title == GOOD_DRAFT.title


def test_appends_required_phrases_when_model_omits_them():
    quest = make_generator(fake_client(response=response())).generate("forest", 3)
    assert "defeat the dragon" in quest.description
    assert "level 3 challenges" in quest.description


_request = httpx.Request("POST", "https://generativelanguage.googleapis.com")


@pytest.mark.parametrize(
    "error",
    [
        genai_errors.ClientError(429, {"error": {"message": "quota exceeded", "status": "RESOURCE_EXHAUSTED"}}),
        genai_errors.ServerError(503, {"error": {"message": "overloaded", "status": "UNAVAILABLE"}}),
        httpx.ConnectError("offline", request=_request),
        httpx2.ConnectError("offline"),  # the SDK may use the httpx2 fork
        httpx2.ReadTimeout("slow"),
    ],
)
def test_falls_back_to_template_on_api_errors(error):
    quest = make_generator(fake_client(error=error)).generate("haunted", 3)
    assert quest.source == "template"


@pytest.mark.parametrize(
    "resp",
    [
        response(block_reason="SAFETY"),
        response(candidates=False),
        response(finish_reason=types.FinishReason.MAX_TOKENS),
        response(finish_reason=types.FinishReason.SAFETY),
        response(parsed=None, text=None),
        response(parsed=None, text="not json"),
        response(parsed=QuestDraft(title=" ", description="d", objectives=["o"], reward="r")),
    ],
)
def test_falls_back_to_template_on_unusable_output(resp):
    assert make_generator(fake_client(response=resp)).generate("desert", 5).source == "template"


def test_missing_api_key_falls_back_instead_of_crashing(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    gen = GeminiQuestGenerator(model="test-model", fallback=TemplateQuestGenerator())
    assert gen.generate("frozen", 2).source == "template"


def test_validates_input_before_calling_the_model():
    client = fake_client(response=response())
    with pytest.raises(QuestValidationError):
        make_generator(client).generate("forest", 9)
    assert client.models.calls == []
