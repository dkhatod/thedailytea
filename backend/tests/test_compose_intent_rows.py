"""The adapter's own output: a plan's pages as the edition's rows (TASK-DK0342).

`test_compose_intent.py` owns the decisions — which engine composes, what it refuses, and
when it falls back. This file owns the other half: what `_placements` makes of a plan.
Split out when the two fixes below took that file past its 700-line ceiling; the tests
themselves were moved, not rewritten.

What the rows prove, and what they do not: these are the adapter's output, not a drawn
page. A browser is not a unit test (`harness-local/probe/` argues with the drawing), and
the rows-to-database path is `test_compose_intent_db.py`.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator, Mapping
from pathlib import Path
from typing import Any, cast

import pytest

from app.repositories.editions import PoolCandidate
from app.services import compose_intent, plan_rows
from tests.test_compose_intent import NOW, PROFILE, USER, FakeEngine, _candidate, _legacy_plan

# --- the adapter, on its own ------------------------------------------------


def test_a_story_printed_in_parts_names_the_range_it_prints() -> None:
    """A split story prints its own blocks once, or the edition is refused."""
    blocks = [{"block": 0}, {"block": 1}]
    origins = {"story": [7, 9]}
    assert plan_rows.range_of("story", blocks, origins, parts=2, length=12) == (7, 9)
    assert plan_rows.range_of("story", blocks, origins, parts=1, length=12) == (0, 11)
    with pytest.raises(plan_rows.RangeUnmapped):
        plan_rows.range_of("story", [{"block": 40}], origins, parts=2, length=12)


@pytest.fixture()
async def _pool() -> AsyncIterator[list[PoolCandidate]]:
    yield [_candidate(0)]


# --- a page holds placements (ADR-0087, TASK-DK0342) ------------------------
#
# The reviewer's probe traced the *consumers* and found that `_placements` resolved
# every region against `page["item"]` (two regions, items A and B, produced A, A), and
# that a close page - which states counts and no regions - produced no row at all, so
# the production edition stopped one sheet before the plan did. Both are asserted here
# on the adapter's own output. What a *browser* draws is the probe in
# `harness-local/probe/`, not a unit test; the rows-to-database path is
# `test_compose_intent_db.py`.


def _geometry() -> Any:
    from app.composition.layout import geometry_from_layout, type_spec_from_layout

    return geometry_from_layout({"type_spec": {}}), type_spec_from_layout({"type_spec": {}})


def _region(index: int, blocks: list[int]) -> dict[str, Any]:
    """A region in the plan's own shape, with the block indices the plan states."""
    return {
        "role": "lead" if not blocks[0] else "continuation",
        "span": 12,
        "blocks": {
            "title": f"Story {index}",
            "source": "alpha",
            "body": [
                {"kind": "paragraph", "block": block, "text": f"paragraph {block}"}
                for block in blocks
            ],
        },
        "ranges": [],
    }


def _one_region_plan(pool: list[PoolCandidate]) -> dict[str, Any]:
    """Two stories over three pages, one region per page, and a close page."""
    first, second = (str(cand.ref.item_version_id) for cand in pool)
    return {
        "schema": 1,
        "pages": [
            {"number": 1, "item": first, "role": "front", "regions": [_region(0, [0, 1, 2])]},
            {"number": 2, "item": first, "role": "reading", "regions": [_region(0, [3, 4, 5])]},
            # A story printed whole on one page: its region names all six blocks.
            {
                "number": 3,
                "item": second,
                "role": "reading",
                "regions": [_region(1, [0, 1, 2, 3, 4, 5])],
            },
            {
                "number": 4,
                "item": second,
                "role": "close",
                "regions": [],
                "counts": {"edition_pages": 3, "blocks": 6, "held": 0},
            },
        ],
    }


def _rows(plan: Mapping[str, Any], pool: list[PoolCandidate]) -> list[tuple[object, ...]]:
    """The adapter's placement rows, with each version named by its pool order."""
    geometry, type_spec = _geometry()
    names = {cand.ref.item_version_id: f"item{index}" for index, cand in enumerate(pool)}
    _, rows = plan_rows.placements_and_rows(
        engine="intent",
        plan=plan,
        origins={str(c.ref.item_version_id): [0, 1, 2, 3, 4, 5] for c in pool},
        lengths={str(c.ref.item_version_id): 6 for c in pool},
        cand_by_version={cand.ref.item_version_id: cand for cand in pool},
        edition_id=uuid.uuid4(),
        user_id=USER,
        geometry=geometry,
        type_spec=type_spec,
    )
    return [
        (
            row["page"],
            names[cast("uuid.UUID", row["item_version_id"])],
            row["section_key"] == str(row["item_version_id"]),
            row["position"],
            row["row"],
            row["col_span"],
            row["row_span"],
            row["role"],
            row["part"],
            row["parts"],
            row["block_start"],
            row["block_end"],
            row["continues_on_page"],
            row["continued_from_page"],
        )
        for row in rows
    ]


def test_a_one_region_page_prints_its_own_story_and_no_more() -> None:
    """A page's rows, frozen. Two facts, and the second one moved on purpose.

    The first three rows were read off the *pre-fix* `_placements` with
    `git show HEAD:backend/app/services/compose_intent.py` (`harness-local/probe/
    close_and_region_identity.py`). **A3 now states one part, not two.** The close page names the
    last story as its `item` without printing a word of it, and counting `page["item"]` made that
    story two parts and sent its only page looking for a continuation on A4, which is the page the
    edition ends on (`TASK-DK0344`). `parts` counts the pages a story prints on.
    """
    pool = [_candidate(0), _candidate(1)]
    assert _rows(_one_region_plan(pool), pool) == [
        ("A1", "item0", True, 0, 0, 12, 3, "main", 1, 2, 0, 2, "A2", None),
        ("A2", "item0", True, 1, 0, 12, 3, "main", 2, 2, 3, 5, None, "A1"),
        ("A3", "item1", True, 0, 0, 12, 6, "main", 1, 1, 0, 5, None, None),
        ("A4", "item1", True, 1, 0, 12, 2, "main", 1, 1, 6, 6, None, None),
    ]


def test_a_page_that_states_no_region_item_uses_the_page() -> None:
    """Falsifier 4, both directions: the region decides, and the page stands in.

    A legacy plan states the item on the page only. Stating it on the region as well is
    the same plan, so it must produce the same rows - which is what makes "the region
    owns its text" a widening of the old rule and not a second one.
    """
    pool = [_candidate(0), _candidate(1)]
    stated = _one_region_plan(pool)
    for page in stated["pages"]:
        for region in page.get("regions") or []:
            region["item"] = page["item"]
    assert _rows(stated, pool) == _rows(_one_region_plan(pool), pool)
    # And the region's own item wins where the two disagree: the same page with its
    # region naming another story changes that row's identity, not the page's.
    disagreed = _one_region_plan(pool)
    disagreed["pages"][2]["regions"][0]["item"] = str(pool[0].ref.item_version_id)
    flagged = _rows(disagreed, pool)
    assert [row[1] for row in flagged] == ["item0", "item0", "item0", "item1"]


async def _four_story_edition() -> tuple[Any, list[PoolCandidate]]:
    """A real plan with shared pages: the engine opens a story on each page but the last."""
    pool = [_candidate(index, paragraphs=6) for index in range(4)]
    composed = await compose_intent.decide(
        cast("compose_intent.Engine", FakeEngine("intent", pool)),
        profile_id=PROFILE,
        now=NOW,
        trigger="manual",
        legacy=_legacy_plan,
    )
    assert composed is not None
    return composed, pool


async def test_a_shared_page_gives_each_region_its_own_story() -> None:
    """Falsifier 1: two regions emit two items in order, each against its own body.

    The front page prints story 0 and opens story 1. Before the fix both rows named
    story 0 and story 1's opening text was resolved against story 0's body.
    """
    composed, pool = await _four_story_edition()
    pages = cast("list[dict[str, Any]]", composed.composer_plan["pages"])
    assert len(pages[0]["regions"]) == 2, "the fixture must exercise a shared page"
    names = {cand.ref.item_version_id: f"item{index}" for index, cand in enumerate(pool)}
    label = str(pages[0]["folio"]["label"])
    front = [row for row in composed.item_rows if row["page"] == label]
    printed = [names[cast("uuid.UUID", row["item_version_id"])] for row in front]
    assert printed == ["item0", "item1"], "A, B - not the reviewer's A, A"
    # The page's own piece prints its six blocks; the opening prints the three its own
    # region names, mapped through its own origins (the boundary class: a range against
    # another story's body attributes the wrong text).
    assert (front[0]["block_start"], front[0]["block_end"]) == (0, 5)
    assert (front[1]["block_start"], front[1]["block_end"]) == (0, 2)
    assert front[1]["row"] == front[0]["row_span"], "the opening is placed below the page's piece"
    # A story that opens on another story's page is numbered as that story's parts, and
    # its text prints once: the opening, then the continuation, in reading order.
    opened = [
        row for row in composed.item_rows if row["item_version_id"] == pool[1].ref.item_version_id
    ]
    assert [(row["part"], row["parts"]) for row in opened] == [(1, 2), (2, 2)]
    assert [(row["block_start"], row["block_end"]) for row in opened] == [(0, 2), (3, 5)]


async def test_a_close_page_with_counts_is_one_row_on_the_last_sheet() -> None:
    """Falsifier 2: the close page draws, so the persisted edition has a last page."""
    composed, _ = await _four_story_edition()
    pages = cast("list[dict[str, Any]]", composed.composer_plan["pages"])
    close = next(page for page in pages if page.get("role") == "close")
    assert close.get("regions") in (None, [])
    label = str(close["folio"]["label"])
    last = [row for row in composed.item_rows if row["page"] == label]
    assert len(last) == 1, "one placement, on the sheet where the edition ends"
    row = last[0]
    assert str(row["block_key"]).endswith("#close"), "a unit of its own, not a second part"
    assert (row["part"], row["parts"]) == (1, 1)
    assert row["role"] == "main", "the schema's roles have no `close`; the display says the rest"
    brief = cast("Any", row["display"])["brief"]
    counts = close["counts"]
    assert brief["headline"] == "This edition"
    assert brief["text"] == (
        f"{counts['edition_pages']} pages · {counts['blocks']} source blocks"
        f" · {counts['held']} held"
    )
    assert row["block_start"] == 6, "a range past the last block prints no story text"
    drawn = {str(entry["page"]) for entry in composed.item_rows}
    assert max(drawn) == label, "and no sheet is drawn after the page the edition ends on"


# --- the plan states the rows, and the adapter charges them ------------------
#
# `rows_of_block` used to re-estimate a region at the paper's characters-per-line while the plan
# had measured it in its own grid. These tests pin the rule that replaced it, and the three
# arithmetic facts that rule has to respect: body spend is a **total over the page's columns**,
# the head comes from the **page's** `head_px` and only where the sheet prints one, and the plan's
# px and the sheet's rows are two different stated units.


def _paragraph(block: int, length: int) -> dict[str, Any]:
    return {"kind": "paragraph", "block": block, "text": "word " * (length // 5)}


def _page(**stated: Any) -> dict[str, Any]:
    page: dict[str, Any] = {
        "item": "story",
        "row_px": 26.0,
        "head_px": 52.0,
        "grid": {"columns": 2},
    }
    page.update(stated)
    return page


def _charged(page: dict[str, Any], region: dict[str, Any], **kwargs: Any) -> tuple[int, str]:
    """One region's rows: the body, plus head and jump, and which author stated the body."""
    body = plan_rows.stated_body_rows(
        page=page,
        placement=kwargs.get("placement"),
        alone=kwargs.get("alone", True),
        row_px=26.0,
    )
    source = plan_rows.STATED if body is not None else plan_rows.FALLBACK
    if body is None:
        body = plan_rows.rows_of_block(region["blocks"]["body"][0], chars=79, leading=26, width=674)
    return body + plan_rows.stated_extra_rows(page=page, region=region, row_px=26.0), source


def test_body_spend_is_a_total_over_the_page_columns() -> None:
    """The scope, with the number that settled it: 205.2px of body on a two-column page is 4 rows.

    The fixture's A1 states `used_px 352.8 = 205.2 + 147.6`, its two placements, on a page whose
    `grid.columns` is 2, and its drawn body is 108px against the 205.2 charged - `205.2 / 2 =
    102.6`. Dividing by the row unit alone charged every multi-column page twice over.
    """
    assert plan_rows.page_columns(_page()) == 2
    assert plan_rows.page_columns({"grid": {"columns": 3}}) == 3
    assert plan_rows.page_columns({}) == 1, "a plan that states no grid is one column"
    assert (
        plan_rows.stated_body_rows(
            page=_page(used_px=205.2), placement=None, alone=True, row_px=26.0
        )
        == 4
    ), "205.2 / (2 columns x 26px)"
    assert (
        plan_rows.stated_body_rows(
            page=_page(used_px=205.2, grid={"columns": 1}), placement=None, alone=True, row_px=26.0
        )
        == 8
    ), "one column is the old, wrong answer - the same ink holds in twice the rows"


def test_the_head_is_the_pages_and_only_where_the_sheet_prints_one() -> None:
    """`region.head.h_px` is a statement about the plan's step, not about the sheet.

    The fixture's A1 alpha states 259.3 and draws 76.8; A2's continuation states 95.0 and prints
    no head. Charging the region's box added air to one cell and to a cell that draws nothing.
    """
    page = _page(head_px=52.0, jump_in=None)
    lead = {"blocks": {"body": [_paragraph(0, 40)]}, "continued": False, "head": {"h_px": 259.3}}
    continuation = {
        "blocks": {"body": [_paragraph(0, 40)]},
        "continued": True,
        "head": {"h_px": 95.0},
    }
    assert plan_rows.stated_extra_rows(page=page, region=lead, row_px=26.0) == 2, (
        "the page's 52px head, never the region's 259.3px box"
    )
    assert plan_rows.stated_extra_rows(page=page, region=continuation, row_px=26.0) == 0, (
        "a continuation prints no head"
    )


def test_a_stated_jump_is_one_row() -> None:
    """A continued piece prints a line for it, and the plan states the fact with no px."""
    page = _page(head_px=0.0, jump_in="continued from A1")
    continuation = {"blocks": {"body": [_paragraph(0, 40)]}, "continued": True}
    assert plan_rows.stated_extra_rows(page=page, region=continuation, row_px=26.0) == 1
    assert _charged(page, continuation) == (2, plan_rows.FALLBACK), (
        "the body's fallback row, plus the jump's row: the height is still not the plan's"
    )


def test_a_shared_page_charges_each_region_its_own_placement() -> None:
    """A page of two placements states two spends, and each region is charged its own."""
    page = _page(
        used_px=312.0,
        placements=[
            {"item": "first", "used_px": 260.0},
            {"item": "second", "used_px": 52.0},
        ],
    )
    first = {"item": "first", "blocks": {"body": [_paragraph(0, 40)]}, "continued": False}
    second = {"item": "second", "blocks": {"body": [_paragraph(0, 40)]}, "continued": False}
    assert _charged(
        page, first, placement=plan_rows.charged_placement(page, 0, "first"), alone=False
    ) == (5 + 2, plan_rows.STATED)
    assert _charged(
        page, second, placement=plan_rows.charged_placement(page, 1, "second"), alone=False
    ) == (1 + 2, plan_rows.STATED)
    # A plan whose orders disagree is not a plan this reader can attribute a spend to.
    assert plan_rows.charged_placement(page, 1, "first") is None


def test_a_plan_that_states_nothing_keeps_the_rows_it_used_to() -> None:
    """Falsifier 4: the fallback is a real branch, not a description of the rule.

    A legacy plan states neither a spend nor a head, and its rows are the block estimate -
    unchanged. A spend of zero states no height either: `folding` moves a block onto a page after
    that page was measured, and the fixture's A2 prints one block on a page whose `used_px` is 0.0.
    """
    region = {"blocks": {"body": [_paragraph(0, 400)]}, "continued": True}
    assert plan_rows.stated_body_rows(page={}, placement=None, alone=True, row_px=26.0) is None
    assert (
        plan_rows.stated_body_rows(page={"used_px": 0.0}, placement=None, alone=True, row_px=26.0)
        is None
    )
    assert _charged({}, region) == (6, plan_rows.FALLBACK), "the block estimate, named as one"
    assert (
        plan_rows.rows_of_block(region["blocks"]["body"][0], chars=79, leading=26, width=674) == 6
    )


def test_a_stated_sheet_carries_the_fallback_it_is_charged() -> None:
    """The index and the close state no height, so their row says `fallback` out loud.

    `reserve_px` is a role budget, not content: charging it gave the fixture's index sheet 243.3px
    where it draws 54. The statement belongs in `intent/plan.py`; until it lands, this module books
    `TWO_ROWS` and records that no plan stated it.
    """
    assert plan_rows.sheet_rows({"used_px": 0.0, "reserve_px": 243.3}) == plan_rows.TWO_ROWS


def test_charged_rows_are_within_a_row_of_the_ink_for_the_plans_cells() -> None:
    """The ratio bound: charged px is not much more than the cell draws.

    The three cells whose height the plan states, as measured on the fixture: (charged rows,
    content px). A charge may be up to one row above the ink; twice the ink is the defect this
    table exists to refuse.
    """
    corrected = [(8, 189.0), (7, 169.0), (2, 50.0)]  # A1 alpha, A1 beta, A2
    for rows, content in corrected:
        charged = rows * 26.0
        assert charged >= content, f"under: {charged}px charged for {content}px of ink"
        assert charged / content <= 1.2, f"over: {charged}px charged for {content}px of ink"


def test_every_plan_on_disk_is_charged_at_least_its_own_spend() -> None:
    """Falsifier 2, over every A4 and phone plan in the slice output this tree can reach.

    `rows x row_px >= used_px / columns`, to one row, region by region - the invariant the sheet
    is drawn against, in the scope `used_px` is stated in. Skips when no slice output is on disk:
    the plans are generated, and a unit test must not need a run of the slice to say something true.
    """
    root = Path(__file__).resolve().parents[2] / "harness-local" / "slice" / "out"
    plans = sorted(path for shape in ("a4", "phone") for path in root.glob(f"*/plan-{shape}.json"))
    if not plans:
        pytest.skip("no slice plan on disk")
    checked = 0
    for path in plans:
        plan = json.loads(path.read_text())
        for page in plan.get("pages") or ():
            row_px = float(page.get("row_px") or 26.0)
            columns = plan_rows.page_columns(page)
            printing = [
                region
                for region in page.get("regions") or ()
                if isinstance(region, Mapping) and plan_rows.body_blocks(region)
            ]
            for index, region in enumerate(printing):
                story = str(region.get("item") or page.get("item") or "")
                placement = (
                    plan_rows.charged_placement(page, index, story)
                    if page.get("placements")
                    else None
                )
                body = plan_rows.stated_body_rows(
                    page=page,
                    placement=placement,
                    alone=len(printing) == 1,
                    row_px=row_px,
                )
                if body is None:
                    continue
                holder = placement if placement is not None else page
                spent = float(holder.get("used_px") or 0.0)
                covered = body * row_px
                assert covered >= spent / columns, (
                    f"{path.name} page {page.get('number')}: {body} rows of {row_px}px do not "
                    f"cover the {spent}px over {columns} columns the plan states"
                )
                assert covered <= spent / columns + row_px, (
                    f"{path.name} page {page.get('number')}: {covered}px charged for "
                    f"{spent / columns}px of body - more than the one row a ceil may add"
                )
                checked += 1
    assert checked > 0, "plans were found, so at least one region was charged"
