"""Edition routes (docs/auth-and-api.md §4; TASK-DK0003).

- `POST /v1/profiles/{id}/editions` enqueues a compose: 202 with a `job_id`,
  200 with the same id while one is already active (idempotent).
- `GET /v1/jobs/{job_id}` — `{status, error}` for the caller's own jobs.
- Edition reads are immutable: long-lived `private` cache + ETag.
- Repo scoping: another user's profile, edition or job is 404, never 403.
"""

from __future__ import annotations

import base64
import hashlib
import json
import uuid
from collections.abc import Mapping
from datetime import UTC, datetime

from fastapi import APIRouter, Cookie, Depends, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin
from app.core.auth import service as auth_service
from app.core.auth.errors import AuthError
from app.core.errors import AppError
from app.services.jobs import enqueue_compose

router = APIRouter(prefix="/v1", tags=["editions"], dependencies=[Depends(require_same_origin)])

SESSION_COOKIE = "tdt_session"
_LIST_CACHE = "private, max-age=60"
_IMMUTABLE_CACHE = "private, max-age=3600, immutable"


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


async def require_user(
    session: AsyncSession = Depends(get_session),
    token: str | None = Cookie(default=None, alias=SESSION_COOKIE),
) -> auth_service.AuthenticatedUser:
    """The caller behind the session cookie; 401 when absent or invalid."""
    if token is None:
        raise AuthError("authentication required")
    return await auth_service.verify_session(session, token)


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


async def _own_profile_id(session: AsyncSession, user_id: uuid.UUID, profile_id: uuid.UUID) -> None:
    """404 (never 403) when the paper is not the caller's."""
    row = await session.execute(
        text("SELECT 1 FROM profiles WHERE id = :p AND user_id = :u"),
        {"p": profile_id, "u": user_id},
    )
    if row.first() is None:
        raise NotFoundError("profile")


@router.post("/profiles/{profile_id}/editions")
async def post_editions(
    profile_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> JSONResponse:
    await _own_profile_id(session, user.id, profile_id)
    now = datetime.now(UTC)
    key = f"compose:{profile_id}:manual"
    existing = await session.scalar(
        text(
            "SELECT id FROM jobs"
            " WHERE user_id = :u AND dedupe_key = :k AND state IN ('pending', 'running')"
        ),
        {"u": user.id, "k": key},
    )
    if existing is not None:
        # Idempotent: a compose for this paper is already in flight.
        return JSONResponse({"job_id": int(existing)}, status_code=200)
    job_id = await enqueue_compose(
        session, user_id=user.id, profile_id=profile_id, slot="manual", now=now
    )
    await session.commit()
    return JSONResponse({"job_id": job_id}, status_code=202)


@router.get("/jobs/{job_id}")
async def get_job(
    job_id: int,
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> dict[str, object]:
    row = await session.execute(
        text("SELECT state, last_error FROM jobs WHERE id = :id AND user_id = :u"),
        {"id": job_id, "u": user.id},
    )
    record = row.mappings().first()
    if record is None:
        raise NotFoundError("job")
    return {"status": record["state"], "error": record["last_error"]}


@router.get("/profiles/{profile_id}/editions")
async def list_editions(
    profile_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
) -> JSONResponse:
    await _own_profile_id(session, user.id, profile_id)
    params: dict[str, object] = {"p": profile_id, "u": user.id, "limit": limit}
    if cursor is None:
        query = (
            "SELECT e.id, e.number, e.composed_at, e.status,"
            " (SELECT count(*) FROM edition_items ei WHERE ei.edition_id = e.id)"
            "  AS item_count, e.cut_window_count, e.cut_seen_count,"
            " (SELECT count(*) FROM edition_cuts ec WHERE ec.edition_id = e.id)"
            "  AS cut_count"
            " FROM editions e"
            " WHERE e.profile_id = :p AND e.user_id = :u"
            " ORDER BY e.composed_at DESC, e.id DESC LIMIT :limit"
        )
    else:
        composed_at, last_id = _decode_cursor(cursor)
        params["cursor_at"] = composed_at
        params["cursor_id"] = last_id
        query = (
            "SELECT e.id, e.number, e.composed_at, e.status,"
            " (SELECT count(*) FROM edition_items ei WHERE ei.edition_id = e.id)"
            "  AS item_count, e.cut_window_count, e.cut_seen_count,"
            " (SELECT count(*) FROM edition_cuts ec WHERE ec.edition_id = e.id)"
            "  AS cut_count"
            " FROM editions e"
            " WHERE e.profile_id = :p AND e.user_id = :u"
            "   AND (e.composed_at, e.id) < (:cursor_at, :cursor_id)"
            " ORDER BY e.composed_at DESC, e.id DESC LIMIT :limit"
        )
    rows = await session.execute(text(query), params)
    items = [
        {
            "id": str(r["id"]),
            "number": r["number"],
            "composed_at": r["composed_at"].isoformat(),
            "status": r["status"],
            "item_count": int(r["item_count"]),
            "cut_window_count": r["cut_window_count"],
            "cut_seen_count": r["cut_seen_count"],
            "cut_count": int(r["cut_count"]),
        }
        for r in rows.mappings()
    ]
    next_cursor = _encode_cursor(items[-1]) if len(items) == limit else None
    return await _etag_body({"items": items, "next_cursor": next_cursor}, _LIST_CACHE)


@router.get("/editions/{edition_id}")
async def get_edition(
    edition_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> JSONResponse:
    row = await session.execute(
        text(
            "SELECT e.id, e.number, e.composed_at, e.status, e.frozen_layout,"
            " e.frozen_sources, e.cut_window_count, e.cut_seen_count"
            " FROM editions e WHERE e.id = :id AND e.user_id = :u"
        ),
        {"id": edition_id, "u": user.id},
    )
    edition = row.mappings().first()
    if edition is None:
        raise NotFoundError("edition")
    items = await session.execute(
        text(
            "SELECT ei.section_key, ei.position, ei.reasons, v.title, v.url"
            " FROM edition_items ei"
            " JOIN item_versions v ON v.id = ei.item_version_id"
            " WHERE ei.edition_id = :id AND ei.user_id = :u"
            " ORDER BY ei.section_key, ei.position"
        ),
        {"id": edition_id, "u": user.id},
    )
    body = {
        "id": str(edition["id"]),
        "number": edition["number"],
        "composed_at": edition["composed_at"].isoformat(),
        "status": edition["status"],
        "frozen_layout": edition["frozen_layout"],
        "frozen_sources": edition["frozen_sources"],
        "cut_window_count": edition["cut_window_count"],
        "cut_seen_count": edition["cut_seen_count"],
        "items": [
            {
                "section_key": r["section_key"],
                "position": r["position"],
                "title": r["title"],
                "url": r["url"],
                "reasons": r["reasons"],
            }
            for r in items.mappings()
        ],
    }
    return await _etag_body(body, _IMMUTABLE_CACHE)


@router.get("/editions/{edition_id}/cuts")
async def get_edition_cuts(
    edition_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> JSONResponse:
    owned = await session.scalar(
        text("SELECT 1 FROM editions WHERE id = :id AND user_id = :u"),
        {"id": edition_id, "u": user.id},
    )
    if owned is None:
        raise NotFoundError("edition")
    rows = await session.execute(
        text(
            "SELECT section_key, item_version_id, source_id, title_snapshot,"
            " url_snapshot, reasons FROM edition_cuts"
            " WHERE edition_id = :id AND user_id = :u"
            " ORDER BY section_key, id"
        ),
        {"id": edition_id, "u": user.id},
    )
    body = {
        "items": [
            {
                "section_key": r["section_key"],
                "item_version_id": str(r["item_version_id"]) if r["item_version_id"] else None,
                "source_id": str(r["source_id"]) if r["source_id"] else None,
                "title": r["title_snapshot"],
                "url": r["url_snapshot"],
                "reasons": r["reasons"],
            }
            for r in rows.mappings()
        ]
    }
    return await _etag_body(body, _IMMUTABLE_CACHE)


def _encode_cursor(item: dict[str, object]) -> str:
    return base64.urlsafe_b64encode(json.dumps([item["composed_at"], item["id"]]).encode()).decode()


def _decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        composed_at, edition_id = json.loads(base64.urlsafe_b64decode(cursor.encode()))
        return datetime.fromisoformat(composed_at), uuid.UUID(edition_id)
    except (ValueError, TypeError) as exc:
        raise CursorError("invalid cursor") from exc
