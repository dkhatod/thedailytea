"""RFC 9457 `problem+json` responses (docs/auth-and-api.md §3).

Layers raise `AppError`; this is the one place that turns it into a response.
Bodies carry a stable `code` and a generic `detail`. Request input is never
echoed back (docs/testing-and-deployment.md: no content logging).
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.status import HTTP_422_UNPROCESSABLE_CONTENT, HTTP_500_INTERNAL_SERVER_ERROR

from app.core.errors import AppError

PROBLEM_JSON = "application/problem+json"
logger = logging.getLogger("app.api")


def problem(
    status: int,
    code: str,
    detail: str,
    *,
    errors: list[dict[str, str]] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body: dict[str, object] = {
        "type": "about:blank",
        "title": code.replace("_", " ").capitalize(),
        "status": status,
        "code": code,
        "detail": detail,
    }
    if errors is not None:
        body["errors"] = errors
    return JSONResponse(body, status_code=status, media_type=PROBLEM_JSON, headers=headers)


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        retry_after = getattr(exc, "retry_after", None)
        headers = {"Retry-After": str(retry_after)} if retry_after is not None else None
        # Per-field `{field, code}` errors, when the error carries them
        # (e.g. `InvalidSettingsError`). Never the offending value.
        errors = getattr(exc, "errors", None)
        return problem(exc.http_status, exc.code, str(exc), errors=errors, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Field path and error type only: pydantic's `input` would echo the
        # password.
        errors = [
            {"field": ".".join(str(p) for p in e["loc"][1:]), "code": e["type"]}
            for e in exc.errors()
        ]
        return problem(
            HTTP_422_UNPROCESSABLE_CONTENT,
            "validation_error",
            "request body is not valid",
            errors=errors,
        )

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception) -> JSONResponse:
        # Class name only: a traceback can carry request content.
        logger.error("unhandled error: %s", type(exc).__name__)
        return problem(HTTP_500_INTERNAL_SERVER_ERROR, "internal_error", "internal error")
