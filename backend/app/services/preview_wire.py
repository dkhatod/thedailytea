"""Preview wire rows and desk fills."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any, cast

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.edition_entries import item_entry
from app.curated.contracts.style import Style
from app.schemas.edition_item import EditionItemEntry
from app.services.composed import Composed
from app.services.editions import DEFAULT_QUIET


def desks_filled(
    style: Style, composed: Composed, plan: Mapping[str, object]
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """One fill line per desk the plan states, and the desks that placed nothing."""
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
    editorial = (composed.composer_plan or {}).get("editorial")
    desks = editorial.get("desks") if isinstance(editorial, Mapping) else None
    return [desk for desk in _list(desks) if isinstance(desk, Mapping)]


def _printed_items(plan: Mapping[str, object]) -> list[str]:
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


async def entries(
    session: AsyncSession, user_id: uuid.UUID, composed: Composed
) -> list[tuple[EditionItemEntry, str | None]]:
    """The plan's rows, named, without item text (ADR-0090), with their frozen source id."""
    versions = composed.item_version_ids
    if not versions:
        return []
    rows = await session.execute(
        text(
            "SELECT v.id, v.item_id, v.title, v.url, v.type,"
            " v.payload->>'open_at' AS open_at,"
            " v.payload->'facts'->>'kind' AS declared_kind, v.published_at, i.source_id"
            " FROM item_versions v"
            " JOIN items i ON i.id = v.item_id AND i.user_id = :u"
            " WHERE v.id = ANY(:ids) AND v.user_id = :u"
        ),
        {"ids": list(versions), "u": user_id},
    )
    content = {row["id"]: row for row in rows.mappings()}
    out: list[tuple[EditionItemEntry, str | None]] = []
    for row in composed.item_rows:
        source = content.get(row.get("item_version_id"))
        if source is None:
            continue
        entry = item_entry(
            {
                **row,
                **cast("Mapping[str, Any]", source),
                "frozen_sources": composed.frozen_sources,
            }
        )
        source_id = source.get("source_id")
        out.append((entry, str(source_id) if source_id is not None else None))
    return out
