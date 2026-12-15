"""A curated paper's preview: the plan its run decided, its rows, and each desk's fill.

One endpoint, two engines (ADR-0088 am.09 step 2; ADR-0089 §1). A legacy paper drafts a
layout and the preview draws it. A curated paper has no layout to draft — the style and the
day decide the paper — so its preview runs the same `CuratedComposeService.run` a compose
runs and answers with what that run decided: the a4 page plan inline, one placement-less
row per printed item, and one fill line per desk. Nothing is written: the run is reads-only.

The mapping lives here rather than in the route because `api/v1/editions.py` is over its
size budget and because the answer is the curated record's, not the transport's: the fields
a stored curated edition carries are the fields this preview carries, so the two cannot
drift (`api/v1/edition_entries.item_entry` is the one owner of a row's shape, and both call
it through an import).
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from datetime import UTC, datetime
from time import perf_counter
from typing import Any, cast

from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.edition_entries import item_entry
from app.core.auth import service as auth_service
from app.core.errors import AppError
from app.curated.contracts.style import Style
from app.schemas.editions import (
    EditionItemEntry,
    EditionPreviewResponse,
    QuietSection,
    SectionFill,
)
from app.services.compose import Composed, ComposeService

# Re-exported: the route asks this module which engine a paper names, so the name a
# curated profile stores lives in exactly one place.
from app.services.curated_compose import CURATED as CURATED
from app.services.editions import DEFAULT_QUIET
from app.services.paper_desks import followed_style

#: The legacy placement fields a curated row does not carry (ADR-0089 §5): the plan places
#: every item, so a curated edition's rows are placement-less, and its detail drops these
#: on the way out. Measured on the live dev paper they were 190 of 335 KB of a detail.
LEGACY_ROW_FIELDS = {
    "page", "row", "col", "col_span", "row_span", "block_key", "role", "part", "parts",
    "continues_on_page", "continued_from_page", "block_start", "block_end", "lines",
    "display", "facets",
}  # fmt: skip

#: The same fields as the row builder reads them: `item_entry` indexes every one of them,
#: and a curated row states none. A row has no placement, so each is null, not absent.
_NO_PLACEMENT: dict[str, object] = dict.fromkeys(LEGACY_ROW_FIELDS | {"payload"}, None)


class PreviewLayoutUnsupported(AppError):
    """A curated paper has no layout to draft, so a draft is refused however it reads."""

    code = "preview_layout_unsupported"
    http_status = 422


class PreviewDeskUnknown(AppError):
    """A question about one desk named a desk this paper does not print."""

    code = "preview_section_unknown"
    http_status = 422


class PreviewSketchUnavailable(AppError):
    """The sketch is the legacy engine's third question, and this engine defers it."""

    code = "preview_sketch_unavailable"
    http_status = 422


def _refused(draft: object, mode: str) -> None:
    """Refuse a question the curated engine does not answer, before the run pays for it.

    A draft layout and a sketch are questions about a paper the curated engine never draws,
    so they are refused however the request reads. The fullest question is answered, and
    only for a desk: see `_desk_unknown`.
    """
    if mode == "sketch":
        raise PreviewSketchUnavailable("a curated preview does not sketch")
    if draft is not None:
        raise PreviewLayoutUnsupported("a curated paper is not drawn from a layout")


def _desk_unknown(style: Style, section: object) -> None:
    """Refuse a fullest question that names no desk this paper prints.

    The vocabulary is the style the run reads, after the paper's own follows
    (`services/paper_desks.followed_style`): a wire desk is a section only when the reader
    follows a topic that makes it one, so asking about an unfollowed one is asking about a
    section the paper does not have. An opt-in desk whose room nobody opened is still a
    section, and its fullest view is the paper, because it prints nothing.
    """
    if not isinstance(section, str) or style.desk_row(section) is None:
        raise PreviewDeskUnknown("a curated preview's fullest question names a desk")


async def preview(
    *,
    session: AsyncSession,
    user: auth_service.AuthenticatedUser,
    profile_id: uuid.UUID,
    draft: object,
    mode: str,
    section: object,
) -> JSONResponse:
    """Answer a curated paper's preview, and write nothing."""
    _refused(draft, mode)
    # The style the run will read, follows included: the desk vocabulary a question may name,
    # and the `page_cap` each fill line states. Read once, outside the timed run.
    style = await followed_style(session, user_id=user.id, profile_id=profile_id)
    if mode == "fullest":
        _desk_unknown(style, section)
    started = perf_counter()
    composed = await ComposeService(session).plan(
        profile_id,
        now=datetime.now(UTC),
        trigger="preview",
        fullest=mode == "fullest",
        subject=section if isinstance(section, str) else None,
    )
    ms = int((perf_counter() - started) * 1000)
    plans = composed.page_plans or {}
    frame_id = next(iter(plans), "")
    plan = plans.get(frame_id)
    fill, quiet = _desks_filled(style, composed, plan) if plan is not None else ([], [])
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
        items=await _entries(session, user.id, composed),
        quiet_sections=cast("list[QuietSection]", quiet),
        notes=[],
        page_count=composed.page_count,
        geometry=cast("dict[str, Any]", composed.geometry),
        type_spec=cast("dict[str, Any]", composed.type_spec),
        composer_version=composed.composer_version,
        plan_index_rows=None,
        ms=ms,
        mode=mode,
        fill=cast("list[SectionFill]", fill),
        # A curated paper stops where its plan stops: the plan is the paper, so it has no
        # ceiling to cut against, and a shape that needs more pages than any paper holds is
        # the plan's own refusal rather than a preview's.
        page_ceiling=composed.page_count,
        ceiling_cuts=composed.ceiling_cuts,
        page_plans={frame_id: plan} if plan is not None else None,
    )
    # A preview is not addressable and must not sit in a cache.
    return JSONResponse(
        body.model_dump(mode="json", exclude={"items": {"__all__": LEGACY_ROW_FIELDS}}),
        headers={"Cache-Control": "no-store"},
    )


def _desks_filled(
    style: Style, composed: Composed, plan: Mapping[str, object]
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """One fill line per desk the plan states, and the desks that placed nothing.

    A legacy section states its allowance as the pages its reader authored; a curated desk
    states it as the `page_cap` a designer tuned on its style row (`None`: as long as its
    reading is), so both say what the desk may spend in the one place a preview reads it.
    `pages_used` counts the pages that state the desk (`Page.desk`), and an item is placed
    when the plan prints it: a desk's `offers` are material the plan could print, so a desk
    that owns items the pour left in More states both numbers honestly.
    """
    printed = set(_printed_items(plan))
    pages = [page for page in _list(plan.get("pages")) if isinstance(page, Mapping)]
    fill: list[dict[str, object]] = []
    quiet: list[dict[str, object]] = []
    for desk in _desks(composed):
        desk_id = desk.get("desk_id")
        if not isinstance(desk_id, str):
            continue
        name = desk.get("name") if isinstance(desk.get("name"), str) else desk_id
        owned = [item for key in ("item_ids", "offers") for item in _list(desk.get(key))]
        placed = sum(1 for item in owned if item in printed)
        row = style.desk_row(desk_id)
        fill.append(
            {
                "section_key": desk_id,
                "title": name,
                "pages_allowance": row.page_cap if row is not None else None,
                "pages_used": sum(1 for page in pages if page.get("desk") == desk_id),
                # A curated sheet has no lettered map: the desk states pages, not a letter.
                "starts_on": None,
                "items_placed": placed,
                "items_available": len(owned),
                "quiet": placed == 0,
                "held_back": [],
            }
        )
        if placed == 0:
            quiet.append({"section_key": desk_id, "title": name, "empty": DEFAULT_QUIET})
    return fill, quiet


def _desks(composed: Composed) -> list[Mapping[str, object]]:
    """The editorial plan's desks: one per desk this paper prints (EditorialPlan.desks)."""
    editorial = (composed.composer_plan or {}).get("editorial")
    desks = editorial.get("desks") if isinstance(editorial, Mapping) else None
    return [desk for desk in _list(desks) if isinstance(desk, Mapping)]


def _printed_items(plan: Mapping[str, object]) -> list[str]:
    """The items the plan prints, in document order, once each (a row is a primitive)."""
    printed: dict[str, None] = {}
    for page in _list(plan.get("pages")):
        primitives = page.get("primitives") if isinstance(page, Mapping) else None
        for primitive in _list(primitives):
            item = primitive.get("item_id") if isinstance(primitive, Mapping) else None
            if isinstance(item, str):
                printed.setdefault(item, None)
    return list(printed)


def _list(value: object) -> list[object]:
    return list(value) if isinstance(value, list) else []


async def _entries(
    session: AsyncSession, user_id: uuid.UUID, composed: Composed
) -> list[EditionItemEntry]:
    """The plan's rows, named — and nothing else the curated detail does not read.

    A curated detail holds no item text (ADR-0090): the plan draws the page and the article
    view fetches one item when a title is opened. The preview reads the same three facts a
    detail names (title, url, the item's own clock) and states no body, no summary and no
    image, so a preview cannot be a copy of the paper the reader has not printed yet.
    """
    versions = composed.item_version_ids
    if not versions:
        return []
    rows = await session.execute(
        text(
            "SELECT id, item_id, title, url, type, published_at,"
            " payload->>'open_at' AS open_at"
            " FROM item_versions WHERE id = ANY(:ids) AND user_id = :u"
        ),
        {"ids": list(versions), "u": user_id},
    )
    content = {row["id"]: row for row in rows.mappings()}
    entries: list[EditionItemEntry] = []
    for row in composed.item_rows:
        source = content.get(row.get("item_version_id"))
        if source is None:
            # A version the plan named but the read cannot see: the preview drops it rather
            # than draw half an item, the same rule the legacy preview follows.
            continue
        entries.append(
            item_entry(
                {
                    **_NO_PLACEMENT,
                    **row,
                    **cast("Mapping[str, Any]", source),
                    "frozen_sources": composed.frozen_sources,
                }
            )
        )
    return entries
