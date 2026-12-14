"""One edition row, as the reader receives it (TASK-DK0332's split, again in DK0344).

`api/v1/editions.py` carried two layers: the rows the reader draws and the routes that decide
what a caller may see. The rows are this module — the join's columns, the body's last gate
(`app.composition.paywall`) and the source name a reader sees — and the routes are that file. It
grew past its recorded budget with one field (`plan_index_rows`), so the layer moved rather than
the number.

Split by layer, not by feature: the stored edition and both previews call `item_entry`, and
they still do, through an import. Nothing about the API's surface changes. The legacy preview's
own read (`preview_entries`, moved here for the same budget reason) is the second function: it
builds the plan's rows and joins each version back, which is this layer's job and not a route's.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from datetime import datetime
from typing import TYPE_CHECKING, Any, cast

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.facets import facets_of
from app.composition.paywall import printable
from app.schemas.editions import EditionItemEntry, FacetArt, FacetView

if TYPE_CHECKING:  # the composed paper names these rows, so the import stays a type one
    from app.services.compose import Composed


def facets_view(
    item_type: object,
    title: object,
    payload: Mapping[str, object],
    published_at: datetime | None,
) -> FacetView:
    """The item's one typed view, derived from the stored version on read."""
    view = facets_of(
        item_type if isinstance(item_type, str) and item_type else "article",
        title if isinstance(title, str) else None,
        payload,
        published_at=published_at,
    )
    return FacetView(
        title=view.title,
        subtitle=view.subtitle,
        art=FacetArt(url=view.art.url, aspect=view.art.aspect) if view.art else None,
        when=view.when,
        when_kind=view.when_kind,
        duration_s=view.duration_s,
        place=view.place,
        badge=view.badge,
        summary=view.summary,
    )


def item_entry(r: Mapping[str, Any]) -> EditionItemEntry:
    """One item row, as the reader receives it.

    A stored edition reads the row from a join; a preview builds the same keys
    from the plan. Both call this, so the two paths cannot drift.
    """
    payload = r["payload"] if isinstance(r["payload"], dict) else {}
    reasons = r["reasons"] if isinstance(r["reasons"], list) else []
    frozen_sources = r["frozen_sources"] if isinstance(r["frozen_sources"], dict) else {}
    published_at = r["published_at"] if isinstance(r["published_at"], datetime) else None
    item_type = r["type"] if isinstance(r["type"], str) and r["type"] else "article"
    # The last gate before a body reaches a browser: a story the pool refused
    # cannot be in this row, and one that somehow is must not hand over text the
    # paper cannot prove is the whole post (`app.composition.paywall`,
    # docs/adr/0070). The summary, the deck and the plate do print: they are what
    # the source publishes to everyone.
    body = payload.get("body") if printable(payload) else None
    # Curated detail projects this small fact without fetching the full article body;
    # preview has the payload already. Sources which make no claim stay in the reader.
    open_at = r.get("open_at", payload.get("open_at"))
    entry = EditionItemEntry(
        section_key=cast("str", r["section_key"]),
        position=cast("int", r["position"]),
        type=r["type"],
        title=r["title"],
        url=r["url"],
        open_at="source" if open_at == "source" else "reader",
        published_at=published_at,
        source=source_name(reasons, frozen_sources),
        source_id=source_id_of(reasons, frozen_sources),
        summary=payload.get("summary"),
        body=body,
        author=payload.get("author"),
        image=payload.get("image"),
        reasons=reasons,
        sketch=bool(r.get("sketch")),
        page=r["page"],
        row=r["row"],
        col=r["col"],
        col_span=r["col_span"],
        row_span=r["row_span"],
        block_key=r["block_key"],
        role=r["role"],
        part=r["part"],
        parts=r["parts"],
        continues_on_page=r["continues_on_page"],
        continued_from_page=r["continued_from_page"],
        block_start=r["block_start"],
        block_end=r["block_end"],
        lines=r["lines"],
        display=r["display"] if isinstance(r["display"], dict) else None,
        facets=facets_view(item_type, r["title"], payload, published_at),
    )
    entry.item_id = str(r["item_id"]) if r.get("item_id") else None
    entry.item_version_id = str(r["item_version_id"]) if r.get("item_version_id") else None
    return entry


def _matched_alias(reasons: list[dict[str, object]]) -> str | None:
    """The alias the matched_feed reason names, or None."""
    for reason in reasons:
        if reason.get("code") != "matched_feed":
            continue
        params = reason.get("params")
        alias = params.get("alias") if isinstance(params, dict) else None
        return alias if isinstance(alias, str) else None
    return None


def source_name(reasons: list[dict[str, object]], frozen_sources: dict[str, object]) -> str | None:
    """The source's display name via the matched_feed reason (ADR-0010)."""
    alias = _matched_alias(reasons)
    if alias is None:
        return None
    source = frozen_sources.get(alias)
    if isinstance(source, dict) and isinstance(source.get("name"), str):
        return source["name"]
    return alias


def source_id_of(reasons: list[dict[str, object]], frozen_sources: dict[str, object]) -> str | None:
    """The frozen snapshot's stable source id for this item (slice D/G2).

    Identity comes from the snapshot frozen at compose — never from
    matching today's names or aliases, which a reused alias or rename
    would silently reassign to a different outlet.
    """
    alias = _matched_alias(reasons)
    if alias is None:
        return None
    source = frozen_sources.get(alias)
    if isinstance(source, dict) and isinstance(source.get("source_id"), str):
        return source["source_id"]
    return None


async def preview_entries(
    session: AsyncSession, user_id: uuid.UUID, composed: Composed
) -> list[EditionItemEntry]:
    """The plan's rows, with the item content the page needs to draw them.

    A legacy preview builds its rows from the plan and reads each version back; a curated
    row needs nothing read back but what its detail names, so its rows are built in
    `services/curated_preview.py`. Both call `item_entry`, the one owner of a row's shape.
    """
    versions = composed.item_version_ids
    if not versions:
        return []
    rows = await session.execute(
        text(
            "SELECT id, item_id, title, url, type, published_at, payload"
            " FROM item_versions WHERE id = ANY(:ids) AND user_id = :u"
        ),
        {"ids": list(versions), "u": user_id},
    )
    content = {row["id"]: row for row in rows.mappings()}
    entries: list[EditionItemEntry] = []
    for row in composed.item_rows:
        if row.get("sketch"):
            # A sample has no stored version: the plan carried what the row needs
            # and the reader draws placeholder type. Sending invented words would
            # be content the paper never printed (ADR-0047 §4).
            entries.append(
                item_entry({**row, "payload": {}, "frozen_sources": composed.frozen_sources})
            )
            continue
        version = row.get("item_version_id")
        source = content.get(version)
        if source is None:
            # A version the plan named but the read cannot see: the preview
            # drops it rather than draw half an item.
            continue
        merged: dict[str, Any] = {**row, "frozen_sources": composed.frozen_sources}
        merged.update(cast("Mapping[str, Any]", source))
        entries.append(item_entry(merged))
    return entries
