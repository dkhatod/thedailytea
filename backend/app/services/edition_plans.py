"""Reading a curated edition's page plan: the judge view and the reader wire (ADR-0089 §6).

The route may not reach a repository (`pyproject.toml`, "Entry points do not touch
repositories or models"), so the reads a page plan needs live here: one repository
call for the stored plan, scoped by the reader, and nothing composed — the plan was
frozen with its edition.

Two views, one stored artifact:

- `page_plan` is the **judge/critic view**: the full stored document, with its ledger,
  findings, score, provenance and page fit records. The critique and the review
  station read it server-side; the reader never fetches it.
- `reader_page_plan` and `reader_plan_wire` are the **reader wire**: the projection in
  `app.services.reader_plan`, optionally sliced to one page, served as canonical JSON or
  as the gzip bytes + ETag stored at publish. Editions composed before the wire table
  existed are projected and compressed on demand and cached in this process (plans
  are write-once, so a cached artifact can never go stale).
"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.page_plans import EditionPagePlanRepo
from app.repositories.plan_wire import EditionPlanWireRepo
from app.services.reader_plan import (
    PlanWire,
    etag_for,
    gzip_bytes,
    json_bytes,
    reader_plan,
    slice_plan,
)

#: On-demand wire artifacts for editions stored before publish precompression. Plans
#: are write-once per (edition, frame), so a cache entry keyed by the row's key cannot
#: answer a different document; the reader is in the key so a warmed entry can never
#: answer a foreign reader (the ownership read is the only check behind the cache).
#: The dict is cleared wholesale past the bound.
_WIRE_CACHE: dict[tuple[str, str, str, int], PlanWire] = {}
_WIRE_CACHE_LIMIT = 512


async def page_plan(
    session: AsyncSession, *, user_id: uuid.UUID, edition_id: uuid.UUID, frame_id: str
) -> dict[str, object] | None:
    """The full stored plan (judge/critic view), or `None` when this reader has none.

    `None` is the answer for another reader's edition and for a frame that was never
    composed alike: the caller answers 404, so neither case can be used to probe for the
    other reader's rows (`docs/auth-and-api.md` §3). This is the stored artifact, not the
    reader wire: the judge reads the ledger, findings and fit records here.
    """
    return await EditionPagePlanRepo(session, user_id=user_id).read(
        edition_id=edition_id, frame_id=frame_id
    )


async def reader_page_plan(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    edition_id: uuid.UUID,
    frame_id: str,
    page: int | None = None,
) -> tuple[dict[str, object], bytes, str] | None:
    """One slice of the reader's projected plan as canonical JSON bytes and its ETag.

    `page` is a page number (`1..page_count`) or `None` for the whole projected plan.
    `None` when this reader has no plan or the plan has no such page.
    """
    stored = await page_plan(session, user_id=user_id, edition_id=edition_id, frame_id=frame_id)
    if stored is None:
        return None
    sliced = slice_plan(reader_plan(stored), page)
    if sliced is None:
        return None
    body = json_bytes(sliced)
    return sliced, body, etag_for(body)


async def reader_plan_wire(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    edition_id: uuid.UUID,
    frame_id: str,
    page: int | None = None,
) -> PlanWire | None:
    """One slice's gzip-9 bytes and strong ETag, read from publish or built once.

    The stored row (`edition_plan_wire`) is the publish-time artifact; an edition
    composed before that table existed is projected, compressed and cached here.
    `None` when this reader has no plan or the plan has no such page.
    """
    page_n = 0 if page is None else page
    wire_repo = EditionPlanWireRepo(session, user_id=user_id)
    stored_wire = await wire_repo.read_wire(edition_id=edition_id, frame_id=frame_id, page_n=page_n)
    if stored_wire is not None:
        packed, etag = stored_wire
        return PlanWire(gzip=packed, etag=etag)
    key = (str(user_id), str(edition_id), frame_id, page_n)
    cached = _WIRE_CACHE.get(key)
    if cached is not None:
        return cached
    stored = await page_plan(session, user_id=user_id, edition_id=edition_id, frame_id=frame_id)
    if stored is None:
        return None
    sliced = slice_plan(reader_plan(stored), page)
    if sliced is None:
        return None
    packed = gzip_bytes(json_bytes(sliced))
    wire = PlanWire(gzip=packed, etag=etag_for(packed))
    if len(_WIRE_CACHE) >= _WIRE_CACHE_LIMIT:
        _WIRE_CACHE.clear()
    _WIRE_CACHE[key] = wire
    return wire
