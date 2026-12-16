"""Production entry point: ``uvicorn runeroute.main:app``.

Wires the generator chosen by environment settings into the API.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI

from runeroute.api import create_app
from runeroute.config import GENERATOR_LLM, Settings
from runeroute.generators import QuestGenerator, TemplateQuestGenerator
from runeroute.store import QuestStore

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("runeroute")


def build_generator(settings: Settings) -> QuestGenerator:
    template = TemplateQuestGenerator()
    if settings.generator != GENERATOR_LLM:
        return template

    # Imported lazily so the `anthropic` package stays an optional dependency.
    try:
        from runeroute.generators.llm import LLMQuestGenerator
    except ImportError:
        logger.warning("RUNEROUTE_GENERATOR=llm but 'anthropic' is not installed; using template generator")
        return template
    logger.info("Using LLM quest generator (model=%s) with template fallback", settings.llm_model)
    return LLMQuestGenerator(model=settings.llm_model, fallback=template)


def build_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    return create_app(generator=build_generator(settings), store=QuestStore(settings.history_capacity))


app = build_app()
