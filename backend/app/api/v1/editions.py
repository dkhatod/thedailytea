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
from time import perf_counter
from typing import Any, Literal, cast

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session, require_same_origin, require_user
from app.api.v1.edition_entries import item_entry, preview_entries
from app.api.v1.pictures import router as pictures_router
from app.composition.page_bounds import edition_pages_max
from app.core.auth import service as auth_service
from app.core.errors import AppError
from app.core.job_keys import dedupe_key
from app.schemas.editions import (
    EditionCutEntry,
    EditionCutsResponse,
    EditionDetailResponse,
    EditionListResponse,
    EditionNote,
    EditionPreviewResponse,
    EditionSummary,
    SectionFill,
)
from app.schemas.jobs import (
    FailedPaperJobResponse,
    FailedPaperJobsResponse,
    JobFailureReason,
    JobStatusResponse,
)
from app.schemas.page_plans import ReaderEditionPlanResponse
from app.services import curated_preview
from app.services.compose import ComposeService
from app.services.composer_record import plan_index_rows
from app.services.edition_plans import reader_page_plan, reader_plan_wire
from app.services.reader_plan import etag_for, json_bytes
from app.services.editions import list_editions as query_editions
from app.services.editions import quiet_sections
from app.services.job_lifecycle import active_state_literals
from app.services.jobs import COMPOSE, enqueue_compose, recent_failed_paper_jobs
from app.services.layouts import validate_layout, without_legacy_feed_keys

# The questions a preview answers (ADR-0047). `today` is the paper as the next
# edition will print it; `fullest` is each section with the window and the seen
# set off, so a reader can see the shape rather than the day's harvest; `sketch`
# composes the shape with sample type, so a reader with three stories can still
# judge a ten-page section (`docs/paper-flow-design.md` §5).
PREVIEW_MODES = frozenset({"today", "fullest", "sketch"})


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

SESSION_COOKIE = "tdt_session"
_LIST_CACHE = "private, max-age=60"
_IMMUTABLE_CACHE = "private, max-age=3600, immutable"
#: The page plan is frozen with its edition: a year, private, never revalidated by URL change.
_PLAN_CACHE = "private, max-age=31536000, immutable"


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


def _etag_matches(header: str | None, etag: str) -> bool:
    """A conditional read matches one of its sent strong ETags (or `*`)."""
    if not header:
        return False
    return any(token.strip() in {"*", etag} for token in header.split(","))


def _plan_slice_response(
    request: Request, body: bytes, etag: str, media_type: str, extra: Mapping[str, str]
) -> Response:
    """One plan representation: private immutable cache, strong ETag, 304 on a match."""
    headers = {"ETag": etag, "Cache-Control": _PLAN_CACHE, **extra}
    if _etag_matches(request.headers.get("if-none-match"), etag):
        return Response(status_code=304, headers=headers)
    return Response(content=body, media_type=media_type, headers=headers)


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
    """Draw the edition a submitted layout would make, and write nothing.

    The plan runs through the same reads and the same solver as a real compose,
    so a preview cannot promise a page the scheduler will not print. A layout
    that would not save is refused here for the same reason: the preview is not
    a place to test a value the paper may not hold.

    `mode` chooses the question: `today` (default) shows what the next edition
    prints; `fullest` shows each section when it is full, with the window and the
    seen set off and every cap kept; `sketch` fills each allowance with sample
    type from the reader's own items, copied, so the shape can be judged before
    the stories exist. All of them answer with `fill`, so a short section can say
    *why* it is short instead of looking broken (TASK-DK0123).
    """
    composer = await _own_profile_id(session, user.id, profile_id)
    body = await request.json()
    draft = body.get("layout") if isinstance(body, dict) else None
    mode = body.get("mode", "today") if isinstance(body, dict) else "today"
    if mode not in PREVIEW_MODES:
        raise PreviewModeError()
    # Every question but "today" is about one section (TASK-DK0180). A preview
    # that names none would have to open the whole paper, which is how one
    # section with no length used to drag the drawing into the page ceiling.
    section = body.get("section") if isinstance(body, dict) else None
    if mode != "today" and not isinstance(section, str):
        raise PreviewSectionError()
    # A draft echoing a stored layout still carries a retired `feed.types`, which
    # the composer ignores. Drop it before the gate, or a reader is told their own
    # paper cannot be drawn for a key nobody reads (services/layouts.py).
    if isinstance(draft, Mapping):
        draft = without_legacy_feed_keys(draft)
    if composer == curated_preview.CURATED:
        # A curated paper has no layout to draw: its preview is the run itself, and
        # services/curated_preview.py answers with the plan that run decided.
        return await curated_preview.preview(
            session=session,
            user=user,
            profile_id=profile_id,
            draft=draft,
            mode=mode,
            section=section,
        )
    validate_layout(draft)
    started = perf_counter()
    composed = await ComposeService(session).plan(
        profile_id,
        now=datetime.now(UTC),
        trigger="preview",
        layout=cast("Mapping[str, Any]", draft),
        fullest=mode in ("fullest", "sketch"),
        sketch=mode == "sketch",
        subject=section,
    )
    ms = int((perf_counter() - started) * 1000)
    entries = await preview_entries(session, user.id, composed)
    seen_sections = {entry.section_key for entry in entries}
    body = EditionPreviewResponse(
        id="",
        profile_id=str(profile_id),
        number=0,
        composed_at=composed.composed_at,
        status="preview",
        frozen_layout=cast("dict[str, Any]", composed.frozen_layout),
        frozen_sources=cast("dict[str, Any]", composed.frozen_sources),
        cut_window_count=composed.window_cuts,
        cut_seen_count=composed.seen_cuts,
        items=entries,
        quiet_sections=quiet_sections(composed.frozen_layout, seen_sections),
        notes=cast("list[EditionNote]", composed.notes),
        page_count=composed.page_count,
        geometry=cast("dict[str, Any]", composed.geometry),
        type_spec=cast("dict[str, Any]", composed.type_spec),
        composer_version=composed.composer_version,
        # The preview draws the same sheet as the stored edition, so it states the same count.
        plan_index_rows=plan_index_rows(composed.composer_plan),
        ms=ms,
        mode=mode,
        fill=cast("list[SectionFill]", composed.fill),
        page_ceiling=edition_pages_max(),
        ceiling_cuts=composed.ceiling_cuts,
    )
    # A preview is not addressable and must not sit in a cache.
    return JSONResponse(body.model_dump(mode="json"), headers={"Cache-Control": "no-store"})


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
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
    cursor: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
) -> JSONResponse:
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
    return await _etag_body(body.model_dump(mode="json"), _LIST_CACHE)


@router.get(
    "/editions/{edition_id}",
    response_model=EditionDetailResponse,
)
async def get_edition(
    edition_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> JSONResponse:
    row = await session.execute(
        text(
            "SELECT e.id, e.profile_id, e.number, e.composed_at, e.status, e.frozen_layout,"
            " e.frozen_sources, e.cut_window_count, e.cut_seen_count, e.page_count,"
            " e.geometry, e.type_spec, e.composer_version, e.composer_plan, e.notes"
            " FROM editions e WHERE e.id = :id AND e.user_id = :u"
        ),
        {"id": edition_id, "u": user.id},
    )
    edition = row.mappings().first()
    if edition is None:
        raise NotFoundError("edition")
    # A curated edition's detail holds no item text (ADR-0090/0089 §7): the *plan* draws the
    # page, and the article view fetches one item when a title is opened
    # (`GET /v1/item-versions/{id}`). Measured on the live dev paper, the unfiltered read was
    # 27.8 MB for 283 items and the database dropped the connection mid-stream.
    curated = str(edition["composer_version"] or "").startswith("curated/")
    columns = (
        "SELECT ei.section_key, ei.position, ei.reasons, v.title, v.url,"
        " v.payload->>'open_at' AS open_at, v.type, v.published_at, v.item_id, ei.item_version_id,"
        " ei.page, ei.row, ei.col, ei.col_span, ei.row_span, ei.block_key,"
        " ei.role, ei.part, ei.parts, ei.continues_on_page, ei.continued_from_page,"
        " ei.block_start, ei.block_end, ei.lines"
        if curated
        else "SELECT ei.section_key, ei.position, ei.reasons, v.title, v.url,"
        " v.type, v.published_at, v.payload, v.item_id, ei.item_version_id,"
        " ei.page, ei.row, ei.col, ei.col_span, ei.row_span, ei.block_key,"
        " ei.role, ei.part, ei.parts, ei.continues_on_page, ei.continued_from_page,"
        " ei.block_start, ei.block_end, ei.lines, ei.display"
    )
    items = await session.execute(
        text(
            columns + " FROM edition_items ei"
            " JOIN item_versions v ON v.id = ei.item_version_id AND v.user_id = :u"
            " WHERE ei.edition_id = :id AND ei.user_id = :u"
            " ORDER BY ei.section_key, ei.position"
        ),
        {"id": edition_id, "u": user.id},
    )
    entries = [
        item_entry(
            {
                **cast("Mapping[str, Any]", r),
                # No payload on a curated read: `item_entry` reads an absent body as none.
                "payload": cast("Mapping[str, Any]", r).get("payload", {}),
                # A curated row prints nothing from `display` either: the plan draws it.
                "display": cast("Mapping[str, Any]", r).get("display"),
                "frozen_sources": edition["frozen_sources"],
            }
        )
        for r in items.mappings()
    ]
    generation_rows = await session.execute(
        text(
            "SELECT scope_key, generation FROM read_clearings"
            " WHERE user_id = :u AND scope_key = ANY(:scopes)"
        ),
        {
            "u": user.id,
            "scopes": ["user", f"paper:{edition['profile_id']}"],
        },
    )
    generations = {r[0]: int(r[1]) for r in generation_rows.all()}
    read_generation = generations.get("user", 0)
    paper_generation = generations.get(f"paper:{edition['profile_id']}", 0)
    body = EditionDetailResponse(
        id=str(edition_id),
        profile_id=str(edition["profile_id"]),
        number=edition["number"],
        composed_at=edition["composed_at"],
        status=edition["status"],
        frozen_layout=edition["frozen_layout"],
        frozen_sources=edition["frozen_sources"],
        cut_window_count=edition["cut_window_count"],
        cut_seen_count=edition["cut_seen_count"],
        items=entries,
        page_count=edition["page_count"],
        geometry=edition["geometry"],
        type_spec=edition["type_spec"],
        composer_version=edition["composer_version"],
        plan_index_rows=plan_index_rows(edition["composer_plan"]),
        quiet_sections=quiet_sections(
            edition["frozen_layout"], {entry.section_key for entry in entries}
        ),
        notes=cast("list[EditionNote]", edition["notes"] or []),
        read_generation=read_generation,
        paper_generation=paper_generation,
    )
    # The plan places every curated item, so its rows carry no legacy placement and no facets
    # (measured: 190 of 335 KB on edition No. 3). `reasons` stay: the reader draws them.
    drop = {"items": {"__all__": curated_preview.LEGACY_ROW_FIELDS}} if curated else None
    return await _etag_body(body.model_dump(mode="json", exclude=drop), _IMMUTABLE_CACHE)


@router.get(
    "/editions/{edition_id}/plan",
    response_model=ReaderEditionPlanResponse,
)
async def get_edition_plan(
    edition_id: uuid.UUID,
    request: Request,
    frame: str = Query(default="a4"),
    page: int | None = Query(default=None, ge=1),
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> Response:
    """One slice of a curated edition's reader page plan (ADR-0089 §6, ADR-0196).

    The wire is the reader's projection (`app.services.reader_plan`): only the fields
    `frontend/src/lib/curated/page-plan.ts` declares, never the ledger, findings, score
    or fit records — those stay on the stored row for the judge/critic view. `page`
    answers one page of the plan (`1..page_count`); without it the whole projected plan
    is answered. The plan row is the artifact, so the read is the scope: another reader's
    edition has no plan and answers 404, exactly as an unknown frame or page does.
    Nothing is composed here; the plan was frozen with its edition.
    """
    answer = await reader_page_plan(
        session, user_id=user.id, edition_id=edition_id, frame_id=frame, page=page
    )
    if answer is None:
        raise NotFoundError("page plan")
    sliced, _, _ = answer
    envelope = {
        "edition_id": str(edition_id),
        "frame_id": frame,
        "schema_version": str(sliced.get("schema_version", "")),
        "page_plan": sliced,
    }
    body = json_bytes(envelope)
    return _plan_slice_response(
        request, body, etag_for(body), "application/json; charset=utf-8", {}
    )


@router.get(
    "/editions/{edition_id}/plan/wire",
    response_class=Response,
    responses={
        200: {
            "description": "The page_plan document as precompressed gzip bytes or canonical JSON.",
            "content": {
                "application/octet-stream": {"schema": {"type": "string", "format": "binary"}}
            },
        }
    },
)
async def get_edition_plan_wire(
    edition_id: uuid.UUID,
    request: Request,
    frame: str = Query(default="a4"),
    page: int | None = Query(default=None, ge=1),
    encoding: Literal["gzip", "identity"] = Query(default="gzip"),
    session: AsyncSession = Depends(get_session),
    user: auth_service.AuthenticatedUser = Depends(require_user),
) -> Response:
    """The reader's wire slice, precompressed at publish (ADR-0196).

    This is the internal hop the SvelteKit plan route reads. The body is the
    `page_plan` document alone (the browser never sees the API envelope): gzip-9 bytes
    stored at publish by `edition_writer` (`encoding=gzip`, the default) or the
    canonical JSON bytes (`encoding=identity`), each with its own strong ETag, a
    one-year private immutable cache and a 304 on a matching `If-None-Match`. The
    `X-Plan-Encoding` header says which representation the octet stream is, so the
    SvelteKit route can set `Content-Encoding` itself without a node fetch decoding it
    (Node's fetch strips a gzip body but keeps the header). No compression happens per
    request.
    """
    extra = {"X-Plan-Encoding": encoding}
    if encoding == "gzip":
        wire = await reader_plan_wire(
            session, user_id=user.id, edition_id=edition_id, frame_id=frame, page=page
        )
        if wire is None:
            raise NotFoundError("page plan")
        return _plan_slice_response(
            request, wire.gzip, wire.etag, "application/octet-stream", extra
        )
    answer = await reader_page_plan(
        session, user_id=user.id, edition_id=edition_id, frame_id=frame, page=page
    )
    if answer is None:
        raise NotFoundError("page plan")
    _, body, etag = answer
    return _plan_slice_response(
        request, body, etag, "application/json; charset=utf-8", extra
    )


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
            "SELECT c.section_key, c.item_version_id, c.source_id, c.title_snapshot,"
            " c.url_snapshot, c.reasons, v.item_id FROM edition_cuts c"
            " LEFT JOIN item_versions v ON v.id = c.item_version_id AND v.user_id = :u"
            " WHERE c.edition_id = :id AND c.user_id = :u"
            " ORDER BY c.section_key, c.id"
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
    return await _etag_body(body.model_dump(mode="json"), _IMMUTABLE_CACHE)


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
