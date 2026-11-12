"""A plan's pages as the edition's rows (TASK-DK0342, TASK-DK0344).

`compose_intent` decides: it sequences the day, it refuses, and it falls back. This module writes
what it decided into the columns the reader draws — one item row per placement, one row for the
page the edition ends on, a cut row per held story and a watermark per printed one.

Split out when `compose_intent` reached its 700-line ceiling with the sequence work; the split is
a move, and the tests that call these functions are the oracle. The one thing that changed with
the move is the refusal `range_of` raises: `RangeUnmapped` here, turned into `IntentRefused` by
the caller, because the refusal type belongs to the engine that decides and a module that raised
it would import the module that imports this one.

How *tall* a placement is, is `plan_charging`: the plan measures, the edition draws, and the
arithmetic between them - and the scope of each of its numbers - is a concern of its own.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from typing import Any, cast

from app.composition.layout import PageGeometry, Placement
from app.composition.typography import TypeSpec
from app.repositories.editions import PoolCandidate
from app.services.composer_record import composer_reason
from app.services.edition_writer import cut_row, item_row
from app.services.plan_charging import (
    FALLBACK,
    STATED,
    TWO_ROWS,
    charged_placement,
    page_columns,
    rows_of_block,
    sheet_rows,
    stated_body_rows,
    stated_extra_rows,
)
from app.services.plan_material import page_label, records

__all__ = [
    "FALLBACK",
    "STATED",
    "TWO_ROWS",
    "RangeUnmapped",
    "charged_placement",
    "close_page",
    "index_page",
    "page_columns",
    "placements_and_rows",
    "printing_stories",
    "rows_of_block",
    "sheet_rows",
    "source_reason",
    "stated_body_rows",
    "stated_extra_rows",
]

CLOSE_HEADLINE = "This edition"
"""What the edition's last page is called. The plan route prints the same two words."""

INDEX_HEADLINE = "Inside this edition"
"""What the edition's contents page is called. The plan route prints the same three words."""


class RangeUnmapped(ValueError):
    """A region's blocks cannot be mapped into its story's stored body."""

    def __init__(self, item: str) -> None:
        super().__init__(item)
        self.item = item


def body_blocks(region: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """The body rows a region prints, in the plan's own order. An empty list prints nothing."""
    frame = region.get("blocks")
    body = frame.get("body") if isinstance(frame, Mapping) else None
    return [entry for entry in body or () if isinstance(entry, Mapping)]


def placements_and_rows(
    *,
    engine: str,
    plan: Mapping[str, object],
    origins: Mapping[str, list[int]],
    lengths: Mapping[str, int],
    cand_by_version: Mapping[uuid.UUID, PoolCandidate],
    edition_id: uuid.UUID,
    user_id: uuid.UUID,
    geometry: PageGeometry,
    type_spec: TypeSpec,
) -> tuple[list[Placement], list[dict[str, object]]]:
    """The plan's pages as edition rows: the reader draws what the plan states.

    One row per region, stacked down the page at the paper's full measure, in the
    plan's own order. The body range is the region's own blocks, so a story that
    continues on the next page prints its first part once.

    Two rules were wrong here (ADR-0087, "What this record over-claimed" 1 and 4): a
    region's story is the **region's** - a page may open a second story - and a close
    page, which states counts and no regions, is still one row, because the reader
    draws a page from its rows and a plan with a last page must leave one.
    """
    size = type_spec.size_px
    leading = type_spec.leading_px
    width = geometry.content_width_px
    chars = max(1, int(width / max(1.0, size * 0.5)))
    pages = records(plan, "pages")
    per_story: dict[str, int] = {}
    for page in pages:
        # `parts` counts the pages a story **prints on**, read from the placements. A page that
        # names a story without printing it does not make it longer: the index sheet and the close
        # page both name the lead, and counting `page["item"]` told the reader the lead continued
        # on a sheet that prints another story (`TASK-DK0344`).
        for carried in printing_stories(page, cand_by_version):
            per_story[carried] = per_story.get(carried, 0) + 1

    placements: list[Placement] = []
    rows: list[dict[str, object]] = []
    positions: dict[str, int] = {}
    written: dict[str, int] = {}
    for index, page in enumerate(pages):
        label = page_label(index)
        row = 0
        own = str(page.get("item") or "")
        drew = 0
        # The regions that print body rows, in the order the page states them: a page whose
        # placements the plan states has one placement per one of these, in the same order.
        printing = [
            region
            for region in page.get("regions") or ()
            if isinstance(region, Mapping) and body_blocks(region)
        ]
        # The unit a plan row is charged in, in px: the paper's leading, widened to the page's own
        # row unit where it states a larger one, so `rows x sheet row_px` never comes out under
        # the `used_px` it was charged from.
        stated_unit = page.get("row_px")
        row_px = max(
            float(leading),
            float(stated_unit) if isinstance(stated_unit, int | float) and stated_unit > 0 else 0.0,
        )
        for region in page.get("regions") or ():
            if not isinstance(region, Mapping):
                continue
            # The region owns its text. A page may carry a second story that opens
            # on it, and resolving every region against the page's item told the
            # reader the wrong story owned the words (ADR-0087, "What this record
            # over-claimed" §1). The page's item is what a plan that states no
            # per-region item means: a legacy plan, and the page's own region.
            story = str(region.get("item") or own)
            blocks = body_blocks(region)
            if not blocks:
                continue
            # The plan's own answer first (`stated_rows`): it measured this region in its own grid
            # and stated what it spends. The block estimate is the fallback for a plan that states
            # nothing, and it is the only case in which this module may invent a height. A page of
            # one such region may state its spend on the page; a page of two states it per
            # placement, and one that does neither falls back rather than charge two regions the
            # whole page.
            body_rows = stated_body_rows(
                page=page,
                placement=(charged_placement(page, drew, story) if len(printing) > 1 else None),
                alone=len(printing) == 1,
                row_px=row_px,
            )
            source = STATED if body_rows is not None else FALLBACK
            if body_rows is None:
                body_rows = sum(
                    rows_of_block(block, chars=chars, leading=leading, width=width)
                    for block in blocks
                )
            height = body_rows + stated_extra_rows(page=page, region=region, row_px=row_px)
            version_id = version_of(story, cand_by_version)
            if version_id is None:
                continue
            written[story] = written.get(story, 0) + 1
            parts = max(1, per_story.get(story, 1))
            start, end = range_of(
                story,
                blocks,
                origins,
                parts=parts,
                length=lengths.get(story, 0),
            )
            placement = Placement(
                item_version_id=version_id,
                section_key=story,
                block_key=story,
                page=label,
                row=row,
                col=0,
                col_span=geometry.columns,
                row_span=max(1, height),
                role="main",
                # A story's own page count is the plan's answer to "how many
                # parts": the plan prints a long read over as many pages as it
                # needs, and each page is one part of the same story.
                lines=max(1, height),
                part=written[story],
                parts=parts,
                block_start=start,
                block_end=end,
                display={"rows": {"source": source}},
                continued_from_page=(
                    page_label(index - 1) if written[story] > 1 and index > 0 else None
                ),
                continues_on_page=(page_label(index + 1) if written[story] < parts else None),
            )
            cand = cand_by_version[version_id]
            position = positions.get(story, 0)
            positions[story] = position + 1
            rows.append(
                item_row(
                    edition_id=edition_id,
                    user_id=user_id,
                    section_key=story,
                    position=position,
                    ref=cand.ref,
                    reasons=(
                        composer_reason("placed-by-plan", page=label, engine=engine),
                        source_reason(cand.ref.source_alias),
                    ),
                    placement=placement,
                )
            )
            placements.append(placement)
            drew += 1
            row += max(1, height)
        if drew == 0 and page.get("role") in ("close", "index"):
            # The close and index pages state counts, a list and the contents, never regions, so
            # the loop above makes nothing of them and the edition ran a sheet short while the
            # plan route drew it (ADR-0087 §4, `TASK-DK0342`). The style says which sheet it is;
            # the row is the reader's only way to turn to it.
            stated_sheet = close_page if page.get("role") == "close" else index_page
            sheet = stated_sheet(
                engine=engine,
                page=page,
                label=label,
                edition_id=edition_id,
                user_id=user_id,
                cand_by_version=cand_by_version,
                positions=positions,
                columns=geometry.columns,
                length=lengths.get(own, 0),
            )
            if sheet is not None:
                placements.append(sheet[0])
                rows.append(sheet[1])
    return placements, rows


def printing_stories(
    page: Mapping[str, Any], cand_by_version: Mapping[uuid.UUID, PoolCandidate]
) -> set[str]:
    """The stories this page prints, read from the regions that carry blocks.

    A region that states no item is the page's own piece, so the page's item stands in. A page
    states a `item` for reasons other than printing it — the index sheet and the close page both
    name the lead — so the answer is the regions, and a region that prints nothing or names a
    story this edition cannot resolve is not a page of that story.
    """
    own = str(page.get("item") or "")
    printed: set[str] = set()
    for region in page.get("regions") or ():
        if not isinstance(region, Mapping) or not body_blocks(region):
            continue
        story = str(region.get("item") or own)
        if version_of(story, cand_by_version) is not None:
            printed.add(story)
    return printed


def source_reason(alias: str) -> dict[str, object]:
    """Which source a row's story came from, in the shape the reader reads (ADR-0010).

    `GET /v1/editions/{id}` names a row's source from a `matched_feed` reason and the
    edition's frozen sources. A row without one reaches the reader with **no source
    line at all**, so every placement states it: the reader cannot say who printed a
    story it cannot name, and a shared page's two regions must not share an answer.
    """
    return {"kind": "rule", "code": "matched_feed", "params": {"alias": alias}}


def close_page(
    *,
    engine: str,
    page: Mapping[str, Any],
    label: str,
    edition_id: uuid.UUID,
    user_id: uuid.UUID,
    cand_by_version: Mapping[uuid.UUID, PoolCandidate],
    positions: dict[str, int],
    columns: int,
    length: int,
) -> tuple[Placement, dict[str, object]] | None:
    """The close page's one row: what the edition did, on the sheet where it ends.

    The plan states this page with `counts`, `archive` and `list` and no regions, and
    the reader draws a page from a row, not from a plan page. So the page gets one
    row of bounded text - not a body range, because no story prints here, and the
    row must not repeat the story the plan names for the page.

    Its identity is a unit of its own (`<item>#<kind>`, part 1 of 1): the page's item
    is already printed, and a database row that claimed a second part of it would be
    either a lie or a refusal (`UNIQUE (edition_id, item_version_id, block_key,
    part)`, migration 0011).
    """
    story = str(page.get("item") or "")
    version_id = version_of(story, cand_by_version)
    if version_id is None:
        return None
    counts = page.get("counts")
    booked = sheet_rows(page)
    placement = Placement(
        item_version_id=version_id,
        section_key=story,
        block_key=f"{story}#close",
        page=label,
        row=0,
        col=0,
        col_span=columns,
        row_span=booked,
        role="main",
        lines=booked,
        part=1,
        parts=1,
        # A range that starts past the last block prints no source text. The brief
        # below is what this row draws; the range says so even if a reader ignored it
        # (`partBlocks` in `frontend/src/lib/layout/page.ts`).
        block_start=length,
        block_end=length,
        display={
            "brief": {
                "headline": CLOSE_HEADLINE,
                "text": closing_sentence(counts),
                "headline_lines": 1,
                "body_lines": 1,
                "truncated": False,
            },
            "rows": {"source": FALLBACK},
        },
    )
    return sheet_row(
        engine=engine,
        story=story,
        label=label,
        edition_id=edition_id,
        user_id=user_id,
        cand_by_version=cand_by_version,
        positions=positions,
        placement=placement,
        reason="edition-ends",
    )


def index_page(
    *,
    engine: str,
    page: Mapping[str, Any],
    label: str,
    edition_id: uuid.UUID,
    user_id: uuid.UUID,
    cand_by_version: Mapping[uuid.UUID, PoolCandidate],
    positions: dict[str, int],
    columns: int,
    length: int,
) -> tuple[Placement, dict[str, object]] | None:
    """The index sheet's one row: what is inside the edition, on the sheet that says so.

    The plan states this page with `index` (attached by `contents.attach` after every sheet
    exists) and no regions, so the region loop makes nothing of it and the reader - which draws a
    page from its rows - ran a sheet short: the close row printed `A4` on a paper the reader could
    turn only three times, and every edition carried `pages-without-rows` (`TASK-DK0340`).

    Its twin is the plan route's own index item (`fromPlan.ts`, `role: 'index'`), so the two
    routes draw one sheet from one shape: a head, a listing, and the pages the listings name. The
    row's role stays `main` because `edition_items_role_known` knows three slots and `index` is not
    one of them; the sheet says what it is in `display.index`, which is what the drawer reads
    (`test_compose_intent_db.py` records the same fact for the close row).
    """
    story = str(page.get("item") or "")
    version_id = version_of(story, cand_by_version)
    if version_id is None:
        return None
    booked = sheet_rows(page)
    placement = Placement(
        item_version_id=version_id,
        section_key=story,
        block_key=f"{story}#index",
        page=label,
        row=0,
        col=0,
        col_span=columns,
        # A head and its listing, in the rows the plan reserved for a page of this role
        # (`sheet_rows`): the drawer measures the listing, the plan books the sheet.
        row_span=booked,
        role="main",
        lines=booked,
        part=1,
        parts=1,
        # Past the last block: the sheet prints the edition's contents, never a story's text.
        block_start=length,
        block_end=length,
        display={
            "index": {
                "headline": INDEX_HEADLINE,
                "text": contents_sentence(page.get("index")),
            },
            "rows": {"source": FALLBACK},
        },
    )
    return sheet_row(
        engine=engine,
        story=story,
        label=label,
        edition_id=edition_id,
        user_id=user_id,
        cand_by_version=cand_by_version,
        positions=positions,
        placement=placement,
        # The index sheet is placed by the plan like any other sheet; it needs no code of its own
        # and `docs/composition.md`'s appendix stays true.
        reason="placed-by-plan",
    )


def sheet_row(
    *,
    engine: str,
    story: str,
    label: str,
    edition_id: uuid.UUID,
    user_id: uuid.UUID,
    cand_by_version: Mapping[uuid.UUID, PoolCandidate],
    positions: dict[str, int],
    placement: Placement,
    reason: str,
) -> tuple[Placement, dict[str, object]] | None:
    """The row for a sheet that states words and no regions, in the shape every row takes."""
    version_id = version_of(story, cand_by_version)
    if version_id is None:
        return None
    position = positions.get(story, 0)
    positions[story] = position + 1
    row = item_row(
        edition_id=edition_id,
        user_id=user_id,
        section_key=story,
        position=position,
        ref=cand_by_version[version_id].ref,
        reasons=(
            composer_reason(reason, page=label, engine=engine),
            source_reason(cand_by_version[version_id].ref.source_alias),
        ),
        placement=placement,
    )
    return placement, row


def contents_sentence(record: object) -> str:
    """The index sheet's listing, in the words the plan route prints for the same sheet.

    `fromPlan.ts` builds it from the plan's own `index` record (`TASK-DK0340`): every printed
    piece with the page it opens on, then every held piece with its reason and no page, because it
    was not printed. Numbers first, title second, entries joined by a middle dot.
    """
    stated = record if isinstance(record, Mapping) else {}
    said: list[str] = []
    for row in stated.get("inside") or ():
        entry = row if isinstance(row, Mapping) else {}
        said.append(f"{entry.get('page') or '—'}\u00a0 {entry.get('title') or ''}".strip())
    for row in stated.get("held") or ():
        entry = row if isinstance(row, Mapping) else {}
        why = (
            str((entry.get("reason") or {}).get("code") or "held")
            if isinstance(entry.get("reason"), Mapping)
            else "held"
        )
        said.append(
            f"not in this edition\u00a0 {entry.get('title') or ''} "
            f"({why.replace('held.', '').replace('-', ' ')})"
        )
    return " · ".join(said)


def closing_sentence(counts: object) -> str:
    """The close page's line, in the words the plan route prints for the same page."""
    stated = counts if isinstance(counts, Mapping) else {}
    return " · ".join(
        (
            f"{stated.get('edition_pages') or 0} pages",
            f"{stated.get('blocks') or 0} source blocks",
            f"{stated.get('held') or 0} held",
        )
    )


def version_of(story: str, cand_by_version: Mapping[uuid.UUID, PoolCandidate]) -> uuid.UUID | None:
    """The candidate a material id names. The material's id is its version id."""
    try:
        found = uuid.UUID(story)
    except ValueError:
        return None
    return found if found in cand_by_version else None


def range_of(
    story: str,
    blocks: Sequence[Mapping[str, Any]],
    origins: Mapping[str, list[int]],
    *,
    parts: int,
    length: int,
) -> tuple[int, int]:
    """The stored-body range (inclusive) this region prints.

    A story with one placement prints its whole body. A story printed in parts
    prints the blocks this page's region names, mapped from the material's block
    indices to the stored body's. When that mapping fails the edition is refused
    rather than written with a range guessed: the alternative is a sentence the
    reader meets twice, or one they never meet (ADR-0013 §11).
    """
    if parts <= 1:
        return 0, max(0, length - 1)
    where = origins.get(story, [])
    mapped = [
        where[int(block["block"])]
        for block in blocks
        if isinstance(block.get("block"), int)
        and 0 <= cast("int", block["block"]) < len(where)
        and where[cast("int", block["block"])] >= 0
    ]
    if not mapped:
        raise RangeUnmapped(story)
    return min(mapped), max(mapped)


def cuts(
    *,
    engine: str,
    plan: Mapping[str, object],
    cand_by_version: Mapping[uuid.UUID, PoolCandidate],
    edition_id: uuid.UUID,
    user_id: uuid.UUID,
    printed: set[uuid.UUID],
) -> list[dict[str, object]]:
    """Every story the plan held, as a cut row the Left out page can read."""
    rows: list[dict[str, object]] = []
    for held in records(plan, "held"):
        if not isinstance(held, Mapping):
            continue
        version_id = version_of(str(held.get("item") or ""), cand_by_version)
        if version_id is None or version_id in printed:
            continue
        reason = held.get("reason")
        reasons = (
            (dict(reason),)
            if isinstance(reason, Mapping)
            else (composer_reason("held-by-plan", engine=engine),)
        )
        rows.append(
            cut_row(
                edition_id=edition_id,
                user_id=user_id,
                section_key=str(held.get("item") or ""),
                cand=cand_by_version[version_id],
                reasons=reasons,
            )
        )
    return rows


def seen(
    *,
    cand_by_version: Mapping[uuid.UUID, PoolCandidate],
    printed: set[uuid.UUID],
    profile_id: uuid.UUID,
    user_id: uuid.UUID,
    edition_id: uuid.UUID,
) -> list[dict[str, object]]:
    """The watermark for the stories this edition printed, and only those."""
    seen: dict[uuid.UUID, dict[str, object]] = {}
    for version_id in printed:
        cand = cand_by_version[version_id]
        ref = cand.ref
        seen[ref.item_id] = {
            "profile_id": profile_id,
            "item_id": ref.item_id,
            "first_edition_id": edition_id,
            "canonical_url": ref.canonical_url,
            "canonical_url_version": 1 if ref.canonical_url is not None else None,
            "user_id": user_id,
        }
    return list(seen.values())
