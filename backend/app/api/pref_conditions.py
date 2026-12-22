"""Request helpers for ETag-preconditioned account preferences."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal
from uuid import UUID

from fastapi import Request, Response
from pydantic import BaseModel

from app.api.deps import SESSION_COOKIE
from app.config import Settings
from app.core.pref_errors import PreconditionFailedError
from app.core.pref_etag import preference_etag, require_if_match

PREF_ERRORS: dict[int | str, dict[str, Any]] = {
    403: {"description": "Origin is not allowed"},
    412: {"description": "Conditional write precondition failed"},
}


def etag_for(
    request: Request,
    settings: Settings,
    *,
    domain: str,
    user_id: UUID,
    saved: bool,
    payload: BaseModel,
) -> str:
    return preference_etag(
        settings.secrets_key.get_secret_value(),
        session_cookie=request.cookies[SESSION_COOKIE],
        domain=domain,
        user_id=str(user_id),
        saved=saved,
        preferences=payload.model_dump(mode="json"),
    )


def existing_etag[Current, Payload: BaseModel](
    request: Request,
    settings: Settings,
    domain: str,
    user_id: UUID,
    saved: bool,
    current: Current,
    to_payload: Callable[[Current], Payload],
) -> str | None:
    if not saved:
        return None
    return etag_for(
        request,
        settings,
        domain=domain,
        user_id=user_id,
        saved=True,
        payload=to_payload(current),
    )


def write_headers(
    response: Response,
    request: Request,
    settings: Settings,
    domain: str,
    user_id: UUID,
    saved: bool,
    payload: BaseModel,
) -> None:
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["ETag"] = etag_for(
        request, settings, domain=domain, user_id=user_id, saved=saved, payload=payload
    )


def write_mode(
    if_match: str | None, if_none_match: Literal["*"] | None
) -> Literal["create", "replace"]:
    if if_none_match == "*" and if_match is None:
        return "create"
    if if_match is not None and if_none_match is None:
        return "replace"
    raise PreconditionFailedError()


__all__ = [
    "PREF_ERRORS",
    "etag_for",
    "existing_etag",
    "require_if_match",
    "write_headers",
    "write_mode",
]
