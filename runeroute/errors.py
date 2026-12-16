"""Exception handlers that give every error response the same JSON shape:

    {"error": {"code": "...", "message": "...", "fields": {...}}}

Clients (and the bundled UI) only have to handle one format, and internal
details such as stack traces are never leaked.
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from runeroute.schemas import INVALID_INPUT_PREFIX, ErrorBody, ErrorResponse, RequestInvalid
from runeroute.validation import QuestValidationError

logger = logging.getLogger(__name__)


def _error(status: int, code: str, message: str, fields: dict[str, str] | None = None) -> JSONResponse:
    body = ErrorResponse(error=ErrorBody(code=code, message=message, fields=fields or {}))
    return JSONResponse(status_code=status, content=body.model_dump())


def _describe_framework_error(err: dict) -> tuple[str, str]:
    """Translate one FastAPI/Pydantic validation error into (field, friendly message)."""
    kind = err.get("type", "")
    loc = [str(part) for part in err.get("loc", ())]
    field = loc[-1] if len(loc) > 1 else "body"

    if kind == "json_invalid":
        return "body", "Request body must be valid JSON, e.g. {\"theme\": \"forest\", \"difficulty\": 3}."
    if loc == ["body"] and kind == "missing":
        return "body", "Request body is required, e.g. {\"theme\": \"forest\", \"difficulty\": 3}."
    if loc == ["body"]:
        return "body", "Request body must be a JSON object, e.g. {\"theme\": \"forest\", \"difficulty\": 3}."
    return field, f"Invalid value for '{field}': {err.get('msg', 'invalid input')}."


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestInvalid)
    async def _request_invalid(_: Request, exc: RequestInvalid) -> JSONResponse:
        return _error(400, "validation_error", exc.message, exc.fields)

    @app.exception_handler(QuestValidationError)
    async def _quest_invalid(_: Request, exc: QuestValidationError) -> JSONResponse:
        return _error(400, "validation_error", f"{INVALID_INPUT_PREFIX} {exc.message}", {exc.field: exc.message})

    @app.exception_handler(RequestValidationError)
    async def _framework_invalid(_: Request, exc: RequestValidationError) -> JSONResponse:
        fields: dict[str, str] = {}
        for err in exc.errors():
            field, message = _describe_framework_error(err)
            fields.setdefault(field, message)
        return _error(400, "validation_error", f"{INVALID_INPUT_PREFIX} " + " ".join(fields.values()), fields)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http_error")
        return _error(exc.status_code, code, str(exc.detail))

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error while serving request")
        return _error(500, "internal_error", "Something went wrong while generating your quest. Please try again.")
