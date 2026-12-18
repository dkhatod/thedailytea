"""The edition routes' own HTTP plumbing: the two errors and the two cached-body helpers.

Split out of `api/v1/editions.py` when that module reached its 529-line budget (the reader-visible
owed-picture count needed room there). Nothing here routes: one ETag body, one owned-paper check
and the two closed error codes the edition reads raise.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Mapping
from typing import cast

from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError


class CursorError(AppError):
    """An opaque cursor that does not decode."""

    code = "invalid_cursor"
    http_status = 400


class NotFoundError(AppError):
    """No row, or no row for this user — deliberately the same.

    404, never 403: a caller cannot probe for the existence of another
    user's resource (docs/auth-and-api.md §3). The scope is in the WHERE
    clause, so an unowned row is simply not found.
    """

    code = "not_found"
    http_status = 404

    def __init__(self, resource: str = "resource") -> None:
        super().__init__(f"{resource} not found")
        self.resource = resource


async def _etag_body(body: Mapping[str, object], cache_control: str) -> JSONResponse:
    """Immutable reads: ETag from the body, long-lived private cache."""
    digest = hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()
    return JSONResponse(
        body,
        headers={
            "ETag": f'"{digest}"',
            "Cache-Control": cache_control,
        },
    )


async def _own_profile_id(session: AsyncSession, user_id: uuid.UUID, profile_id: uuid.UUID) -> str:
    """404 (never 403) when the paper is not the caller's, and the engine that prints it."""
    row = await session.execute(
        text("SELECT composer FROM profiles WHERE id = :p AND user_id = :u"),
        {"p": profile_id, "u": user_id},
    )
    composer = row.scalar_one_or_none()
    if composer is None:
        raise NotFoundError("profile")
    return cast("str", composer)
