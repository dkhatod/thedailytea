"""The one RFC 9457 problem+json serializer."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse

from .registry import REGISTRY
from .request_ids import ensure_request_id
from .spec import ErrorRegistry, ErrorSpec, status_title

PROBLEM_JSON = "application/problem+json"
logger = logging.getLogger("app.platform.errors")


def _spec(registry: ErrorRegistry, code: str) -> ErrorSpec:
    spec = registry.get(code)
    if spec is not None:
        return spec
    logger.error("unknown error code: %s", code)
    return registry.spec_for("internal_error")


def problem(
    request: Request,
    status: int,
    code: str,
    *,
    errors: list[dict[str, Any]] | None = None,
    errors_truncated: bool = False,
    headers: dict[str, str] | None = None,
    retry_after: int | float | str | None = None,
    registry: ErrorRegistry = REGISTRY,
) -> JSONResponse:
    spec = _spec(registry, code)
    request_id = ensure_request_id(request)
    body: dict[str, Any] = {
        "type": "about:blank",
        "title": status_title(spec.status),
        "status": spec.status,
        "code": spec.code,
        "category": spec.category.value,
        "detail": spec.detail,
        "request_id": request_id,
        "retryable": spec.retryable,
    }
    if errors:
        body["errors"] = errors
        if errors_truncated:
            body["errors_truncated"] = True
    out_headers = {"Cache-Control": "private, no-store", "X-Request-ID": request_id}
    if headers:
        out_headers.update(headers)
    if spec.status == 401:
        out_headers.setdefault("WWW-Authenticate", 'Cookie realm="thedailytea"')
    if retry_after is not None and spec.status in (409, 429, 503):
        out_headers.setdefault("Retry-After", str(retry_after))
    return JSONResponse(body, status_code=spec.status, media_type=PROBLEM_JSON, headers=out_headers)
