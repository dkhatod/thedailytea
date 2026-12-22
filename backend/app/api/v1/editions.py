"""Edition routes (docs/auth-and-api.md §4; TASK-DK0003).

- `POST /v1/profiles/{id}/editions` enqueues a compose: 202 with a `job_id`,
  200 with the same id while one is already active (idempotent).
- `GET /v1/jobs/{job_id}` — `{status, error}` for the caller's own jobs.
- Edition reads are immutable: long-lived `private` cache + ETag.
- Repo scoping: another user's profile, edition or job is 404, never 403.
"""

from __future__ import annotations

import base64
import json
import uuid
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.api.v1.edition_lookup import router as edition_lookup_router
from app.api.v1.edition_plan import router as edition_plan_router
from app.api.v1.pictures import router as pictures_router
from app.core.auth import service as auth_service
from app.core.errors import AppError
from app.core.job_keys import dedupe_key
from app.http_caching import etag_body
from app.schemas.editions import (
    EditionCutEntry,
    EditionCutsResponse,
    EditionDetailResponse,
    EditionListResponse,
    EditionPreviewResponse,
    EditionSummary,
)
from app.schemas.jobs import (
    FailedPaperJobResponse,
    FailedPaperJobsResponse,
    JobFailureReason,
    JobStatusResponse,
)
from app.services import curated_preview
from app.services.edition_detail import read_edition_detail
from app.services.edition_readable import readable_edition
from app.services.editions import list_editions as query_editions
from app.services.job_lifecycle import active_state_literals
from app.services.jobs import COMPOSE, enqueue_compose, recent_failed_paper_jobs

# why: preview answers today and fullest; sketch died with the legacy engine · ADR-0088 am.09
PREVIEW_MODES = frozenset({"today", "fullest"})


class PreviewModeError(AppError):
    """A preview mode the route does not answer."""

    code = "invalid_preview_mode"
    http_status = 422


class PreviewSectionError(AppError):
    """A question about a section, asked without naming one (TASK-DK0180)."""

    code = "preview_section_required"
    http_status = 422


router = APIRouter(prefix="/v1", tags=["editions"], dependencies=[Depends(require_same_origin)])

# The picture route lives in its own module (ADR-0090) and rides this router, so the
# application's router list does not grow for one route.
router.include_router(pictures_router)
router.include_router(edition_lookup_router)
router.include_router(edition_plan_router)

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


async def _own_profile_id(session: AsyncSession, user_id: uuid.UUID, profile_id: uuid.UUID) -> None:
    """404 (never 403) when the paper is not the caller's."""
    row = await session.execute(
        text("SELECT 1 FROM papers WHERE id = :p AND user_id = :u"),
        {"p": profile_id, "u": user_id},
    )
    if row.scalar_one_or_none() is None:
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
    key = dedupe_key(COMPOSE, user.id, profile_id, "manual")
    existing = await session.scalar(
        text(
            "SELECT id FROM jobs"  # noqa: S608
            f" WHERE user_id = :u AND dedupe_key = :k AND state IN ({active_state_literals()})"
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


@router.post(
    "/profiles/{profile_id}/editions/preview",
    response_model=EditionPreviewResponse,
)
async def post_edition_preview(
    profile_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> JSONResponse:
    """Draw the paper the next edition would print, and write nothing.

    Preview is curated-only: `services.curated_preview.preview` runs the same
    engine a compose does and returns the plan it decided. A draft `layout` is
    refused with `preview_layout_unsupported` (422) and is never composed; a
    `sketch` request is refused as an unknown mode (`invalid_preview_mode`).

    `mode` chooses the question: `today` (default) shows what the next edition
    prints; `fullest` shows one desk when it is full, with that desk's window
    and seen set off and every cap kept. Both answer with `fill`, so a short
    desk can say *why* it is short instead of looking broken (TASK-DK0123).
    """
    await _own_profile_id(session, user.id, profile_id)
    body = await request.json()
    draft = body.get("layout") if isinstance(body, dict) else None
    mode = body.get("mode", "today") if isinstance(body, dict) else "today"
    if mode not in PREVIEW_MODES:
        raise PreviewModeError()
    # Every question but "today" is about one desk (TASK-DK0180). A preview that
    # names none would have to open the whole paper.
    section = body.get("section") if isinstance(body, dict) else None
    if mode != "today" and not isinstance(section, str):
        raise PreviewSectionError()
    return await curated_preview.preview(
        session=session,
        user=user,
        profile_id=profile_id,
        draft=draft,
        mode=mode,
        section=section,
    )


@router.get("/jobs/failures")
async def list_failed_paper_jobs(
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
    limit: int = Query(default=20, ge=1, le=100),
    profile_id: uuid.UUID | None = None,
    unresolved: bool = False,
    error_code: Literal["edition_page_limit"] | None = None,
) -> FailedPaperJobsResponse:
    if profile_id is not None:
        await _own_profile_id(session, user.id, profile_id)
    jobs = await recent_failed_paper_jobs(
        session,
        user_id=user.id,
        limit=limit,
        profile_id=profile_id,
        unresolved=unresolved,
        error_code=error_code,
    )
    return FailedPaperJobsResponse(items=[FailedPaperJobResponse(**job) for job in jobs])


@router.get("/jobs/{job_id}")
async def get_job(
    job_id: int,
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> JobStatusResponse:
    row = await session.execute(
        text("SELECT state, last_error, result FROM jobs WHERE id = :id AND user_id = :u"),
        {"id": job_id, "u": user.id},
    )
    record = row.mappings().first()
    if record is None:
        raise NotFoundError("job")
    result = record["result"] if isinstance(record["result"], dict) else {}
    reason = result.get("reason")
    return JobStatusResponse(
        status=record["state"],
        error=record["last_error"],
        reason=JobFailureReason(**reason) if isinstance(reason, dict) else None,
    )


@router.get("/profiles/{profile_id}/editions", response_model=EditionListResponse)
async def list_editions(
    profile_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
) -> Response:
    await _own_profile_id(session, user.id, profile_id)
    decoded = _decode_cursor(cursor) if cursor is not None else None
    rows = await query_editions(
        session,
        profile_id=profile_id,
        user_id=user.id,
        limit=limit,
        cursor=decoded,
    )
    items = [
        EditionSummary(
            id=str(r["id"]),
            number=r["number"],
            composed_at=r["composed_at"],
            status=r["status"],
            item_count=int(r["item_count"]),
            cut_window_count=r["cut_window_count"],
            cut_seen_count=r["cut_seen_count"],
            cut_count=int(r["cut_count"]),
        )
        for r in rows
    ]
    next_cursor = _encode_cursor(items[-1]) if len(items) == limit else None
    body = EditionListResponse(items=items, next_cursor=next_cursor)
    return await etag_body(request, body.model_dump(mode="json"), _LIST_CACHE)


@router.get(
    "/editions/{edition_id}",
    response_model=EditionDetailResponse,
)
async def get_edition(
    edition_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> Response:
    body = await read_edition_detail(session, user_id=user.id, edition_id=edition_id)
    if body is None:
        raise NotFoundError("edition")
    # The plan places every curated item, so its rows carry no legacy placement and no facets
    # (measured: 190 of 335 KB on edition No. 3). `reasons` stay: the reader draws them.
    drop = {"items": {"__all__": curated_preview.LEGACY_ROW_FIELDS}}
    return await etag_body(request, body.model_dump(mode="json", exclude=drop), _IMMUTABLE_CACHE)


@router.get("/editions/{edition_id}/cuts")
async def get_edition_cuts(
    edition_id: uuid.UUID,
    request: Request,
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> Response:
    if not await readable_edition(session, user_id=user.id, edition_id=edition_id):
        raise NotFoundError("edition")
    rows = await session.execute(
        text(
            "SELECT c.rundown_group AS section_key, c.item_version_id, c.source_id,"
            " c.title_snapshot, c.url_snapshot, c.reasons, v.item_id FROM edition_cuts c"
            " LEFT JOIN item_versions v ON v.id = c.item_version_id AND v.user_id = :u"
            " WHERE c.edition_id = :id AND c.user_id = :u"
            " ORDER BY c.rundown_group, c.id"
        ),
        {"id": edition_id, "u": user.id},
    )
    body = EditionCutsResponse(
        items=[
            EditionCutEntry(
                section_key=r["section_key"],
                item_id=str(r["item_id"]) if r["item_id"] else None,
                item_version_id=str(r["item_version_id"]) if r["item_version_id"] else None,
                source_id=str(r["source_id"]) if r["source_id"] else None,
                title=r["title_snapshot"],
                url=r["url_snapshot"],
                reasons=r["reasons"],
            )
            for r in rows.mappings()
        ]
    )
    return await etag_body(request, body.model_dump(mode="json"), _IMMUTABLE_CACHE)


def _encode_cursor(item: EditionSummary) -> str:
    return base64.urlsafe_b64encode(
        json.dumps([item.composed_at.isoformat(), item.id]).encode()
    ).decode()


def _decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        composed_at, edition_id = json.loads(base64.urlsafe_b64decode(cursor.encode()))
        return datetime.fromisoformat(composed_at), uuid.UUID(edition_id)
    except (ValueError, TypeError) as exc:
        raise CursorError("invalid cursor") from exc
