"""Validated X-Request-ID handling shared by middleware and error handlers."""

from __future__ import annotations

import re
import secrets
from contextvars import ContextVar

from fastapi import FastAPI, Request

_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
request_id_var: ContextVar[str] = ContextVar("request_id", default="-")


def _incoming(request: Request) -> str | None:
    value = request.headers.get("X-Request-ID")
    if value and _REQUEST_ID.fullmatch(value):
        return value
    return None


def ensure_request_id(request: Request) -> str:
    current = getattr(request.state, "request_id", None)
    if isinstance(current, str) and current:
        return current
    value = _incoming(request) or secrets.token_hex(16)
    request.state.request_id = value
    return value


def install_request_ids(app: FastAPI) -> None:
    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        value = ensure_request_id(request)
        token = request_id_var.set(value)
        try:
            response = await call_next(request)
        finally:
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = value
        return response
