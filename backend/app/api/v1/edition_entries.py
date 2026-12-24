"""One edition row, as the reader receives it (TASK-DK0332's split, again in DK0344).

`api/v1/editions.py` carried two layers: the rows the reader draws and the routes that decide
what a caller may see. The rows are this module — the join's columns, the body's last gate
(`app.core.paywall`) and the source name a reader sees — and the routes are that file. It
grew past its recorded budget with one field (`plan_index_rows`), so the layer moved rather than
the number.

Split by layer, not by feature: the stored edition and the curated preview call `item_entry`,
so the two paths cannot drift.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, cast

from app.core.paywall import printable
from app.schemas.editions import EditionItemEntry


def item_entry(r: Mapping[str, Any]) -> EditionItemEntry:
    """One item row, as the reader receives it.

    A stored edition reads the row from a join; a preview builds the same keys
    from the plan. Both call this, so the two paths cannot drift.
    """
    raw_payload = r.get("payload")
    payload: Mapping[str, Any] = (
        cast("Mapping[str, Any]", raw_payload) if isinstance(raw_payload, Mapping) else {}
    )
    reasons = r["reasons"] if isinstance(r["reasons"], list) else []
    frozen_sources = r["frozen_sources"] if isinstance(r["frozen_sources"], dict) else {}
    published_at = r["published_at"] if isinstance(r["published_at"], datetime) else None
    # The last gate before a body reaches a browser: a story the pool refused
    # cannot be in this row, and one that somehow is must not hand over text the
    # paper cannot prove is the whole post (`app.core.paywall`,
    # docs/plugins.md). The summary, the deck and the plate do print: they are what
    # the source publishes to everyone.
    body = payload.get("body") if printable(payload) else None
    # Curated detail projects this small fact without fetching the full article body;
    # preview has the payload already. Sources which make no claim stay in the reader.
    open_at = r.get("open_at", payload.get("open_at"))
    entry = EditionItemEntry(
        section_key=cast("str", r.get("section_key", r.get("rundown_group"))),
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
