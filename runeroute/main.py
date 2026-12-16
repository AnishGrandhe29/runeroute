"""Production entry point: ``uvicorn runeroute.main:app``.

Wires the generator chosen by environment settings into the API.
"""

from __future__ import annotations

import logging

from dotenv import find_dotenv, load_dotenv
from fastapi import FastAPI

from runeroute.api import create_app
from runeroute.config import GENERATOR_CLAUDE, GENERATOR_GEMINI, GENERATOR_OPENAI, Settings
from runeroute.generators import QuestGenerator, TemplateQuestGenerator
from runeroute.store import QuestStore

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("runeroute")


def build_generator(settings: Settings) -> QuestGenerator:
    template = TemplateQuestGenerator()

    # Provider modules are imported lazily so their SDKs stay optional
    # dependencies: a missing SDK degrades to the template generator.
    try:
        if settings.generator == GENERATOR_CLAUDE:
            from runeroute.generators.claude import ClaudeQuestGenerator

            logger.info("Using Claude quest generator (model=%s) with template fallback", settings.claude_model)
            return ClaudeQuestGenerator(model=settings.claude_model, fallback=template)
        if settings.generator == GENERATOR_GEMINI:
            from runeroute.generators.gemini import GeminiQuestGenerator

            logger.info("Using Gemini quest generator (model=%s) with template fallback", settings.gemini_model)
            return GeminiQuestGenerator(model=settings.gemini_model, fallback=template)
        if settings.generator == GENERATOR_OPENAI:
            from runeroute.generators.openai_gen import OpenAIQuestGenerator

            logger.info("Using OpenAI quest generator (model=%s) with template fallback", settings.openai_model)
            return OpenAIQuestGenerator(model=settings.openai_model, fallback=template)
    except ImportError as e:
        logger.warning("RUNEROUTE_GENERATOR=%s but its SDK is not installed (%s); using template generator", settings.generator, e.name)
    return template


def build_app(settings: Settings | None = None) -> FastAPI:
    if settings is None:
        # Pick up a git-ignored .env from the folder the app is run in. Real environment
        # variables still take precedence (override=False is the default).
        load_dotenv(find_dotenv(usecwd=True))
        settings = Settings.from_env()
    return create_app(generator=build_generator(settings), store=QuestStore(settings.history_capacity))


app = build_app()
