"""FastAPI handlers that map every error onto the problem+json contract."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.errors import AppError

from .fields import normalize_app_errors, normalize_validation_errors
from .registry import REGISTRY
from .request_ids import ensure_request_id, request_id_var
from .spec import ErrorRegistry
from .wire import problem

logger = logging.getLogger("app.platform.errors")

_FRAMEWORK_CODES = {
    400: "invalid_json",
    401: "auth_error",
    403: "role_required",
    404: "not_found",
    405: "method_not_allowed",
    410: "page_expired",
    413: "payload_too_large",
    415: "unsupported_media_type",
    422: "validation_error",
    429: "rate_limited",
    500: "internal_error",
    502: "provider_unavailable",
    503: "settings_unavailable",
}


def _framework_code(status: int) -> str:
    return _FRAMEWORK_CODES.get(status, "internal_error")


def _framework_headers(exc: StarletteHTTPException) -> dict[str, str] | None:
    if not exc.headers:
        return None
    headers: dict[str, str] = {}
    for key in ("Allow", "Retry-After"):
        value = exc.headers.get(key)
        if value is not None:
            headers[key] = value
    return headers or None


def install_error_handlers(app: FastAPI, registry: ErrorRegistry = REGISTRY) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError):
        spec = registry.get(exc.code)
        if spec is None:
            request_id = ensure_request_id(request)
            logger.error("unknown error code: %s request_id=%s", exc.code, request_id)
            return problem(request, 500, "internal_error", registry=registry)
        if exc.http_status != spec.status:
            request_id = ensure_request_id(request)
            logger.error("error status mismatch: %s request_id=%s", spec.code, request_id)
        raw_errors = getattr(exc, "errors", None)
        errors: list[dict[str, Any]] = []
        truncated = False
        if raw_errors:
            errors, truncated = normalize_app_errors(
                exc.code, raw_errors, request_path=request.url.path
            )
        retry_after = getattr(exc, "retry_after", None)
        return problem(
            request,
            spec.status,
            spec.code,
            errors=errors or None,
            errors_truncated=truncated,
            retry_after=retry_after if spec.status in (429, 503) else None,
            registry=registry,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(request: Request, exc: RequestValidationError):
        raw = exc.errors()
        if any(error.get("type") == "json_invalid" for error in raw):
            return problem(request, 400, "invalid_json", registry=registry)
        body = exc.body if isinstance(exc.body, dict) else {}
        tag = body.get("type")
        if isinstance(tag, str):
            raw = [
                {
                    **error,
                    "loc": tuple(
                        part
                        for index, part in enumerate(error.get("loc", ()))
                        if not (index == 1 and part == tag)
                    ),
                }
                if len(error.get("loc", ())) >= 3
                and error["loc"][0] == "body"
                and error["loc"][1] == tag
                else error
                for error in raw
            ]
        errors, truncated = normalize_validation_errors(raw)
        return problem(
            request,
            422,
            "validation_error",
            errors=errors,
            errors_truncated=truncated,
            registry=registry,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException):
        code = _framework_code(exc.status_code)
        return problem(
            request,
            exc.status_code,
            code,
            headers=_framework_headers(exc),
            registry=registry,
        )

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception):
        request_id = ensure_request_id(request)
        token = request_id_var.set(request_id)
        try:
            logger.error("unhandled error: %s request_id=%s", type(exc).__name__, request_id)
        finally:
            request_id_var.reset(token)
        return problem(request, 500, "internal_error", registry=registry)
