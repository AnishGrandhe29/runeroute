import os
import random

import pytest
from fastapi.testclient import TestClient

from runeroute.api import create_app
from runeroute.generators import TemplateQuestGenerator
from runeroute.store import QuestStore

_PROVIDER_KEYS = ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "OPENAI_API_KEY", "OPENAI_ADMIN_KEY")


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch):
    """Keep tests independent of the developer's shell and local .env file.

    Importing runeroute.main loads .env into os.environ, so without this a
    local RUNEROUTE_OPENAI_MODEL (or a real API key) could change results.
    """
    for name in list(os.environ):
        if name.startswith("RUNEROUTE_") or name in _PROVIDER_KEYS:
            monkeypatch.delenv(name)


@pytest.fixture
def store():
    return QuestStore()


@pytest.fixture
def client(store):
    app = create_app(generator=TemplateQuestGenerator(rng=random.Random(42)), store=store)
    # raise_server_exceptions=False lets us assert on the 500 handler's response.
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c
