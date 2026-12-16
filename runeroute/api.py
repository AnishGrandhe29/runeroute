"""FastAPI application factory and routes.

``create_app`` takes its collaborators as arguments (dependency injection),
so tests can pass a seeded generator or a fake, and production wiring lives
in one place (``runeroute.main``).
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Query, Request, status
from fastapi.responses import FileResponse

from runeroute import __version__
from runeroute.domain import DIFFICULTY_TIERS, Quest, Theme
from runeroute.errors import register_error_handlers
from runeroute.generators import QuestGenerator
from runeroute.schemas import DifficultyInfo, ErrorResponse, OptionsResponse, QuestRequest, RecentQuestsResponse
from runeroute.store import DEFAULT_RECENT_LIMIT, QuestStore

STATIC_DIR = Path(__file__).parent / "static"

_ERRORS = {400: {"model": ErrorResponse, "description": "Invalid input"}}


def create_app(generator: QuestGenerator, store: QuestStore) -> FastAPI:
    app = FastAPI(
        title="RuneRoute Quest Builder",
        version=__version__,
        description="Generate unique story quests from a theme and a difficulty tier (1-5).",
    )
    app.state.generator = generator
    app.state.store = store
    register_error_handlers(app)

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/health", tags=["meta"])
    def health(request: Request) -> dict[str, str]:
        return {"status": "ok", "generator": getattr(request.app.state.generator, "source", "unknown")}

    @app.get("/api/options", response_model=OptionsResponse, tags=["quests"])
    def options() -> OptionsResponse:
        """The valid themes and difficulty tiers, e.g. to populate a form."""
        return OptionsResponse(
            themes=Theme.values(),
            difficulties=[
                DifficultyInfo(level=t.level, label=t.label, recommended_party_level=t.party_level)
                for t in DIFFICULTY_TIERS.values()
            ],
        )

    # Sync handlers on purpose: FastAPI runs them in a worker thread, so a
    # blocking LLM call does not stall the event loop.
    @app.post("/api/quests", response_model=Quest, status_code=status.HTTP_201_CREATED, responses=_ERRORS, tags=["quests"])
    def create_quest(payload: QuestRequest, request: Request) -> Quest:
        """Generate a new quest and add it to the recent-quests history."""
        theme, difficulty = payload.validated()
        quest = request.app.state.generator.generate(theme, difficulty)
        request.app.state.store.add(quest)
        return quest

    @app.get("/api/quests/recent", response_model=RecentQuestsResponse, responses=_ERRORS, tags=["quests"])
    def recent_quests(
        request: Request,
        limit: int = Query(DEFAULT_RECENT_LIMIT, ge=1, le=DEFAULT_RECENT_LIMIT),
    ) -> RecentQuestsResponse:
        """The most recently generated quests (newest first, up to 5)."""
        quests = request.app.state.store.recent(limit)
        return RecentQuestsResponse(count=len(quests), quests=quests)

    return app
