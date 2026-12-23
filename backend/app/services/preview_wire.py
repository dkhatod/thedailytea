"""Preview wire rows, desk fills and legacy-placement constants."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any, cast

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.edition_entries import item_entry
from app.curated.contracts.style import Style
from app.repositories.item_payload import open_at, payload_object
from app.schemas.editions import EditionItemEntry
from app.services.composed import Composed
from app.services.editions import DEFAULT_QUIET

# why: legacy placement fields a curated row does not carry; detail drops them · docs/data-model.md
LEGACY_ROW_FIELDS = {
    "page", "row", "col", "col_span", "row_span", "block_key", "role", "part", "parts",
    "continues_on_page", "continued_from_page", "block_start", "block_end", "lines",
    "display", "facets",
}  # fmt: skip

# why: item_entry reads every placement field; curated rows state them null · docs/data-model.md
_NO_PLACEMENT: dict[str, object] = dict.fromkeys(LEGACY_ROW_FIELDS | {"payload"}, None)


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
) -> list[EditionItemEntry]:
    """The plan's rows, named, without item text (ADR-0090)."""
    versions = composed.item_version_ids
    if not versions:
        return []
    rows = await session.execute(
        text(
            "SELECT id, item_id, title, url, type, published_at, payload, payload_brotli"
            " FROM item_versions WHERE id = ANY(:ids) AND user_id = :u"
        ),
        {"ids": list(versions), "u": user_id},
    )
    content: dict[Any, dict[str, Any]] = {}
    for mapping in rows.mappings():
        row: dict[str, Any] = dict(mapping)
        payload = payload_object(row.pop("payload"), row.pop("payload_brotli"))
        row["open_at"] = open_at(payload)
        content[row["id"]] = row
    out: list[EditionItemEntry] = []
    for row in composed.item_rows:
        source = content.get(row.get("item_version_id"))
        if source is None:
            continue
        out.append(
            item_entry(
                {
                    **_NO_PLACEMENT,
                    **row,
                    **cast("Mapping[str, Any]", source),
                    "frozen_sources": composed.frozen_sources,
                }
            )
        )
    return out
