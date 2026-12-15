#!/usr/bin/env python
"""Check composed editions against the page contract (docs/page-contract.md).

This is the conformance check the document names: it reads **real editions from
the database**, builds the same `PageSnapshot` the composer's own assertion
uses, and reports every broken bound. It changes nothing.

    uv run python scripts/check_page_contract.py --edition latest
    uv run python scripts/check_page_contract.py --edition latest --recompose
    uv run python scripts/check_page_contract.py --all
    uv run python scripts/check_page_contract.py --edition latest --snapshot-out FILE

`--recompose` lays the edition's own items out again with the current composer
(the same frozen layout, geometry and type spec, the same selected items) and
checks the result. That is how the contract is proven on a real paper after a
fix without printing a new edition into the database.

Exit codes: 0 when no violation has severity "error" (advisory violations are
printed but do not fail), 1 otherwise. A broken database read exits 2.
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from collections.abc import Mapping, Sequence
from typing import Any

import sqlalchemy as sa

from app.composition.layout import (
    Block,
    BlockItem,
    PageGeometry,
    Section,
    blocks_of,
    item_blocks,
    item_text,
    pages_of,
    solve,
    type_spec_from_layout,
)
from app.composition.page_contract import (
    ROLE_TYPE_PX,
    PageSnapshot,
    PlacementRow,
    Violation,
    check,
    measure_of,
    text_columns,
)
from app.composition.typography import TypeSpec
from app.config import load_settings
from app.db import create_sync_engine_from_settings

# --- Reading one edition from the database ---------------------------------


_EDITION_SQL = sa.text(
    "SELECT e.id, e.profile_id, e.number, e.composer_version, e.page_count,"
    " e.geometry, e.type_spec, e.frozen_layout, e.layout_schema"
    " FROM editions e WHERE e.id = :id"
)

_ITEMS_SQL = sa.text(
    "SELECT ei.item_version_id, ei.section_key, ei.position, ei.block_key, ei.page,"
    " ei.row, ei.col, ei.col_span, ei.row_span, ei.lines, ei.part, ei.parts,"
    " ei.block_start, ei.block_end, ei.continues_on_page, ei.role, ei.display,"
    " v.title, v.payload"
    " FROM edition_items ei JOIN item_versions v ON v.id = ei.item_version_id"
    " WHERE ei.edition_id = :id ORDER BY ei.section_key, ei.position"
)


def _uuid(value: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise SystemExit(f"not an edition id: {value!r} (use --edition latest or an id)") from exc


def _latest_edition(engine: sa.Engine, *, edition: str | None) -> uuid.UUID:
    """The named edition, or the newest ready one."""
    with engine.connect() as connection:
        if edition and edition != "latest":
            found = connection.execute(
                sa.text("SELECT id FROM editions WHERE id = :id"), {"id": _uuid(edition)}
            ).scalar()
            if found is None:
                raise SystemExit(f"edition {edition} not found")
            return found
        found = connection.execute(
            sa.text("SELECT id FROM editions ORDER BY composed_at DESC LIMIT 1")
        ).scalar()
        if found is None:
            raise SystemExit("no editions in this database")
        return found


def _all_editions(engine: sa.Engine) -> list[uuid.UUID]:
    with engine.connect() as connection:
        statement = sa.text("SELECT id FROM editions ORDER BY composed_at DESC")
        return list(connection.execute(statement).scalars())


def _block_styles(layout: Mapping[str, object]) -> dict[tuple[str, str], str | None]:
    """The authored style of every block, keyed by (section, block)."""
    styles: dict[tuple[str, str], str | None] = {}
    sections = layout.get("sections")
    raw_schema = layout.get("schema")
    schema = raw_schema if isinstance(raw_schema, int) else 3
    if not isinstance(sections, list):
        return styles
    for section in sections:
        if not isinstance(section, Mapping):
            continue
        key = section.get("key")
        if not isinstance(key, str):
            continue
        for spec in blocks_of(section, schema):
            styles[(key, spec.key)] = spec.style
    return styles


def _role_name(style: str | None, span: int) -> str:
    if style in ROLE_TYPE_PX:
        return style
    return "brief" if span <= 4 else "story"


def read_edition(engine: sa.Engine, edition_id: uuid.UUID) -> dict[str, Any]:
    """The edition's placements, layout and frozen page, as plain data."""
    with engine.connect() as connection:
        edition = connection.execute(_EDITION_SQL, {"id": edition_id}).mappings().first()
        if edition is None:
            raise SystemExit(f"edition {edition_id} not found")
        items = list(connection.execute(_ITEMS_SQL, {"id": edition_id}).mappings())
    return {"edition": dict(edition), "items": [dict(item) for item in items]}


def snapshot_of(data: Mapping[str, Any]) -> tuple[PageSnapshot, TypeSpec, PageGeometry]:
    """The checker's input, built from one edition exactly as the composer would."""
    edition = data["edition"]
    geometry = PageGeometry(
        page=(edition.get("geometry") or {}).get("page", "a4"),
        columns=int((edition.get("geometry") or {}).get("columns", 12)),
        gutter_px=int((edition.get("geometry") or {}).get("gutter_px", 12)),
    )
    type_spec = _type_spec(edition)
    layout = edition.get("frozen_layout") or {}
    styles = _block_styles(layout)
    schema = int(layout.get("schema", 3))
    section_pages: dict[str, int | None] = {}
    for section in layout.get("sections") or []:
        if isinstance(section, Mapping) and isinstance(section.get("key"), str):
            section_pages[section["key"]] = pages_of(section, schema)

    rows: list[PlacementRow] = []
    for item in data["items"]:
        if not item.get("page"):
            continue
        span = int(item.get("col_span") or 1)
        style = styles.get((item["section_key"], item.get("block_key") or ""))
        display = item.get("display") if isinstance(item.get("display"), dict) else {}
        unit = display.get("unit") if isinstance(display, dict) else None
        rows.append(
            PlacementRow(
                item=str(item["item_version_id"]),
                section=str(item["section_key"]),
                block=str(item.get("block_key") or "main"),
                page=str(item["page"]),
                row=int(item.get("row") or 0),
                col=int(item.get("col") or 0),
                span=span,
                rows=int(item.get("row_span") or 1),
                part=int(item.get("part") or 1),
                parts=int(item.get("parts") or 1),
                role=(
                    "tile"
                    if item.get("role") == "tile"
                    else str(unit)
                    if isinstance(unit, str)
                    else _role_name(style, span)
                ),
            )
        )
    snapshot = PageSnapshot(
        rows=tuple(rows),
        page_count=int(edition.get("page_count") or 0),
        rows_per_page=geometry.rows_per_page(type_spec.leading_px),
        section_pages=section_pages,
        columns=geometry.columns,
        content_width_px=geometry.content_width_px,
        gutter_px=geometry.gutter_px,
    )
    return snapshot, type_spec, geometry


def _type_spec(edition: Mapping[str, Any]) -> TypeSpec:
    raw = edition.get("type_spec")
    if not isinstance(raw, Mapping):
        return TypeSpec()
    try:
        return TypeSpec(
            family=str(raw.get("family", TypeSpec.family)),
            weight=int(raw.get("weight", TypeSpec.weight)),
            size_px=int(raw.get("size_px", TypeSpec.size_px)),
            leading_px=int(raw.get("leading_px", TypeSpec.leading_px)),
            column_px=int(raw.get("column_px", TypeSpec.column_px)),
        )
    except (ValueError, TypeError, LookupError):
        return type_spec_from_layout({"type": raw})


# --- Recomposing from the edition's own items ------------------------------


def recompose(
    data: Mapping[str, Any], *, type_spec: TypeSpec, geometry: PageGeometry
) -> tuple[PageSnapshot, list[str]]:
    """Lay the edition's own items out with the current composer.

    Selection is not re-run: the edition already holds the items its sections
    selected. Everything the page contract governs (blocks, spans, rows, pages,
    clipping) is recomputed, which is exactly what the contract is about.
    """
    edition = data["edition"]
    layout = edition.get("frozen_layout") or {}
    schema = int(layout.get("schema", 3))
    # One row per *part*, so an item that split appears several times. The
    # composer places the item, not its parts: deduplicate by item version,
    # keeping the edition's own order.
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    seen: set[object] = set()
    for item in sorted(data["items"], key=lambda entry: int(entry.get("position") or 0)):
        version = item["item_version_id"]
        if version in seen:
            continue
        seen.add(version)
        grouped.setdefault((item["section_key"], item.get("block_key") or "main"), []).append(item)

    sections: list[Section] = []
    for section in layout.get("sections") or []:
        if not isinstance(section, Mapping) or not isinstance(section.get("key"), str):
            continue
        specs = blocks_of(section, schema)
        blocks: list[Block] = []
        for spec in specs:
            entries = grouped.get((section["key"], spec.key), [])
            blocks.append(
                Block(
                    key=spec.key,
                    media=spec.media,
                    style=spec.style,
                    items=tuple(
                        BlockItem(
                            item_version_id=entry["item_version_id"],
                            text=item_text(entry.get("title"), entry.get("payload") or {}),
                            blocks=item_blocks(entry.get("payload") or {}),
                            title=entry.get("title"),
                            summary=(entry.get("payload") or {}).get("summary"),
                            byline=(entry.get("payload") or {}).get("author"),
                        )
                        for entry in entries
                    ),
                )
            )
        sections.append(
            Section(key=section["key"], blocks=tuple(blocks), pages=pages_of(section, schema))
        )

    notes: list[str] = []
    if not any(block.items for section in sections for block in section.blocks):
        notes.append("the edition holds no placed items to recompose")
    plan = solve(sections=tuple(sections), geometry=geometry, type_spec=type_spec)
    rows = tuple(
        PlacementRow(
            item=str(placement.item_version_id),
            section=placement.section_key,
            block=placement.block_key,
            page=placement.page,
            row=placement.row,
            col=placement.col,
            span=placement.col_span,
            rows=placement.row_span,
            part=placement.part,
            parts=placement.parts,
            role=(
                "tile" if placement.role == "tile" else str(placement.display.get("unit", "story"))
            ),
        )
        for placement in plan.placements
    )
    snapshot = PageSnapshot(
        rows=rows,
        page_count=plan.page_count,
        rows_per_page=geometry.rows_per_page(type_spec.leading_px),
        section_pages={section.key: section.pages for section in sections},
        columns=geometry.columns,
        content_width_px=geometry.content_width_px,
        gutter_px=geometry.gutter_px,
    )
    if plan.dropped:
        notes.append(f"{len(plan.dropped)} item(s) could not be placed")
    notes.append(f"arrangement: {plan.candidate}")
    return snapshot, notes


# --- Reporting -------------------------------------------------------------


def _pages(snapshot: PageSnapshot) -> dict[str, list[PlacementRow]]:
    by_page: dict[str, list[PlacementRow]] = {}
    for row in snapshot.rows:
        by_page.setdefault(row.page, []).append(row)
    return by_page


def metrics(snapshot: PageSnapshot, type_spec: TypeSpec) -> list[dict[str, object]]:
    """The contract's numbers, per page, from the placements alone."""
    by_page = _pages(snapshot)
    fold = snapshot.rows_per_page // 2
    out: list[dict[str, object]] = []
    for page, rows in by_page.items():
        sizes = {ROLE_TYPE_PX.get(row.role, 22) for row in rows}
        measures = [
            measure_of(
                row.span,
                1 if row.role in ("brief", "rail", "pointer") else text_columns(row.span),
                type_spec,
                content_width_px=snapshot.content_width_px,
                columns=snapshot.columns,
                gutter_px=snapshot.gutter_px,
            )
            for row in rows
        ]
        out.append(
            {
                "page": page,
                "entries_in_fold": sum(
                    1
                    for row in rows
                    if row.part == 1 and row.row < snapshot.rows_per_page and row.row < fold
                ),
                "entries": sum(1 for row in rows if row.part == 1),
                "rows": snapshot.rows_per_page,
                "type_sizes": sorted(sizes),
                "min_measure": min(measures) if measures else 0,
                "furniture_rows": min(row.row for row in rows),
                "items": len({row.item for row in rows}),
            }
        )
    return out


def _sizes(metric: Mapping[str, object]) -> list[int]:
    raw = metric.get("type_sizes")
    return [value for value in raw if isinstance(value, int)] if isinstance(raw, list) else []


def story_share(snapshot: PageSnapshot) -> tuple[str, int, int]:
    """The item that occupies the most of the paper, by printed area and pages.

    Area, not page count: a continuation page is nearly all one story, so
    counting pages would call every jump page a monopoly. Area measures what a
    reader actually sees (rows x columns) and still names the dominant story.
    """
    area: dict[str, int] = {}
    pages: dict[str, set[str]] = {}
    for row in snapshot.rows:
        area[row.item] = area.get(row.item, 0) + row.rows * row.span
        pages.setdefault(row.item, set()).add(row.page)
    if not area:
        return ("", 0, 0)
    item = max(area, key=lambda key: area[key])
    total = sum(area.values())
    return (item, area[item], total)


def report(
    title: str, snapshot: PageSnapshot, type_spec: TypeSpec, violations: Sequence[Violation]
) -> None:
    print(f"\n== {title}")
    print(
        f"   pages={len({row.page for row in snapshot.rows})} "
        f"rows/page={snapshot.rows_per_page} placements={len(snapshot.rows)}"
    )
    width = max((len(row.page) for row in snapshot.rows), default=2)
    for metric in metrics(snapshot, type_spec):
        sizes = ", ".join(f"{size}px" for size in _sizes(metric))
        print(
            f"   {str(metric['page']).ljust(width)}  "
            f"entries in the first fold: {metric['entries_in_fold']:<2} "
            f"entries: {metric['entries']:<2} "
            f"items: {metric['items']:<2} "
            f"sizes: {sizes:<22} "
            f"min measure: {metric['min_measure']:>2} chars  "
            f"furniture: {metric['furniture_rows']} rows"
        )
    _item, occupied, total = story_share(snapshot)
    if total:
        share = 100 * occupied / total
        print(f"   one story: {share:.0f}% of the printed area ({occupied}/{total} row-columns)")
    errors = [v for v in violations if v.severity == "error"]
    warnings = [v for v in violations if v.severity != "error"]
    if not violations:
        print("   conforms: no violations")
    for violation in errors:
        print(f"   ERROR {violation.page}: {violation.code} — {violation.detail}")
    for violation in warnings:
        print(f"   warn  {violation.page}: {violation.code} — {violation.detail}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--edition",
        default="latest",
        help="'latest' (default) or an edition id",
    )
    parser.add_argument("--all", action="store_true", help="check every edition")
    parser.add_argument(
        "--recompose",
        action="store_true",
        help="re-lay the edition's own items with the current composer, then check that",
    )
    parser.add_argument(
        "--snapshot-out",
        default=None,
        help="write the checked snapshot as JSON (the replay fixture format)",
    )
    parser.add_argument("--json", action="store_true", help="print violations as JSON")
    args = parser.parse_args(argv)

    engine = create_sync_engine_from_settings(load_settings())
    try:
        ids = _all_editions(engine) if args.all else [_latest_edition(engine, edition=args.edition)]
        failures = 0
        for edition_id in ids:
            data = read_edition(engine, edition_id)
            edition = data["edition"]
            label = (
                f"edition No. {edition['number']} "
                f"({edition_id}, composer {edition['composer_version']})"
            )
            snapshot, type_spec, geometry = snapshot_of(data)
            checked = snapshot
            notes: list[str] = []
            if args.recompose:
                checked, notes = recompose(data, type_spec=type_spec, geometry=geometry)
            violations = check(checked, type_spec=type_spec)
            if args.json:
                print(
                    json.dumps(
                        {
                            "edition": str(edition_id),
                            "recomposed": args.recompose,
                            "violations": [
                                {
                                    "severity": v.severity,
                                    "page": v.page,
                                    "code": v.code,
                                    "detail": v.detail,
                                }
                                for v in violations
                            ],
                        },
                        indent=2,
                    )
                )
            else:
                title = label + (" (recomposed)" if args.recompose else "")
                report(title, checked, type_spec, violations)
                for note in notes:
                    print(f"   note: {note}")
            if args.snapshot_out:
                with open(args.snapshot_out, "w", encoding="utf-8") as handle:
                    json.dump(checked.to_json(), handle, indent=2)
                    handle.write("\n")
            failures += sum(1 for v in violations if v.severity == "error")
        return 1 if failures else 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    sys.exit(main())
