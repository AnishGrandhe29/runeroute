import random

import pytest
from fastapi.testclient import TestClient

from runeroute.api import create_app
from runeroute.generators import TemplateQuestGenerator
from runeroute.store import QuestStore


@pytest.fixture
def store():
    return QuestStore()


@pytest.fixture
def client(store):
    app = create_app(generator=TemplateQuestGenerator(rng=random.Random(42)), store=store)
    # raise_server_exceptions=False lets us assert on the 500 handler's response.
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c
