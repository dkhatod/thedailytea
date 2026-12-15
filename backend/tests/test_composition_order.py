"""Metamorphic relations for order, linkage and page legality.

The unit tests pin one paper at a time; these tests pin *relations* between a
paper's placements. Each feeds seeded synthetic material from
`tests.metamorphic_specs` through the real walk — or calls the numbering and
contract passes directly, where the walk builds legal pages by construction —
and asserts one invariant the contract actually promises:

- geometry: no overlaps, nothing leaves the page, reading order is page
  order, and the contract gate (`plan._enforce_contract`) refuses exactly
  the error-severity violations, never a warning;
- first appearance: items first appear in the order they were offered
  (`walk.walk_section` places a section in its authored block order;
  §9's order lever);
- split stories partition their body with no gap and no repeat, and the
  parts of one unit are linked by jump pointers (`walk_story` module
  docstring; `plan._number_parts`, which links by unit sequence, not
  adjacency);
- a contents line names only a page ahead of it (ADR-0045 §2 and the
  contents pass in `plan._number_parts`);
- within one block, removing an item leaves earlier blockmates untouched: a
  story's tail finishes before its neighbour in the same block begins
  (`walk_story.drain_block_tail`).

Two relations from the brief are deliberately *not* asserted, because no
contract promises them:

- **House-keeping same-page.** `BlockItem` carries no house/story key
  (`measure.BlockItem` fields), and ADR-0019 continuations put a story's
  later parts on their own pages by design — same-page is anti-promised.
- **General locality.** Across blocks, a tail drains at section end
  (`walk_story.drain_parts`), a section re-walks without shed items
  (`walk.fit_section`), `solve` picks a whole-section candidate
  (`plan._solve_once`), and `place` may retry without the index rows
  (`plan.place`). Each legitimately reflows earlier placements when later
  material changes; only the within-block form above is structural.

The paper's shape — ceiling, conservation, stated cuts, determinism,
monotonicity, truncated tails — is `test_composition_metamorphic.py`. The
material builders and the shared conservation check live in
`tests.metamorphic_specs.py`.
"""

from __future__ import annotations

import dataclasses
import uuid
from itertools import pairwise

import pytest
from hypothesis import given, settings
from hypothesis import seed as hypo_seed

from app.composition.arrange import LayoutPlan
from app.composition.layout import Block, Section
from app.composition.page_check import check
from app.composition.page_snapshot import PageContractError, PageSnapshot, PlacementRow
from app.composition.plan import _enforce_contract, _number_parts
from app.composition.sheet import Placement
from tests.metamorphic_specs import (
    GEOM,
    SPEC,
    biased_paper_specs,
    build_paper,
    place_paper,
    seeded_rng,
    synthetic_paper,
)

# --- Geometry and reading order ---------------------------------------------------


def _page_order(plan) -> dict[str, int]:
    order: dict[str, int] = {}
    for placement in plan.placements:
        order.setdefault(placement.page, len(order))
    return order


def test_reading_order_is_page_order() -> None:
    """Relation: placements are emitted in (page, row, col) order. Promise:
    `test_reading_order_is_page_order`'s rule generalised — the plan is the
    order the renderer draws in, so any inversion would print later material
    above earlier. Failure means the stored edition's reading sequence
    contradicts its pages."""
    for seed in range(32):
        sections, spans, _ = synthetic_paper(seeded_rng(2800 + seed))
        plan = place_paper(sections, spans)
        order = _page_order(plan)
        keys = [(order[p.page], p.row, p.col) for p in plan.placements]
        assert keys == sorted(keys), f"seed={seed}"


def test_no_two_placements_overlap_and_none_leaves_the_page() -> None:
    """Relation: placement rectangles are pairwise disjoint per page and lie
    inside the grid. Promise: the contract gate (`plan._enforce_contract`)
    refuses an overlapping or page-leaving plan, so a returned plan must
    already satisfy it. Failure means two stories print on top of each other
    or past the bottom margin — the TASK-DK0072 defect class."""
    rows_per_page = GEOM.rows_per_page(SPEC.leading_px)
    for seed in range(32):
        sections, spans, _ = synthetic_paper(seeded_rng(2900 + seed))
        plan = place_paper(sections, spans)
        taken: dict[tuple[str, int, int], uuid.UUID] = {}
        for p in plan.placements:
            assert p.row + p.row_span <= rows_per_page, f"seed={seed} {p.page} row overflow"
            assert p.col + p.col_span <= GEOM.columns, f"seed={seed} {p.page} col overflow"
            for row in range(p.row, p.row + p.row_span):
                for col in range(p.col, p.col + p.col_span):
                    cell = (p.page, row, col)
                    assert cell not in taken, f"seed={seed} cell {cell} shared"
                    taken[cell] = p.item_version_id


def test_the_contract_gate_refuses_only_errors_and_needs_the_type_spec() -> None:
    """Relation: `_enforce_contract` raises `PageContractError` carrying
    exactly the error-severity violations — warnings never refuse a plan —
    and a measure error (found only when the type spec is passed to
    `check`) refuses too. Promise: `plan._enforce_contract` filtering
    `v.severity == "error"` and passing `type_spec`, so a composer bug
    cannot reach the reader as a clipped page while an advisory fill note
    cannot refuse a legal paper. `place()` cannot be driven to violating
    placements (the walk builds legal pages by construction), so the
    private gate is called on fabricated placements directly — the
    precedent is `_require_complete` in `test_edition_preview_modes.py`.
    The raw `check` snapshot is built alongside to prove each plan really
    carries the severities claimed. Failure means a broken bound prints,
    a warning refuses the paper, or the measure bound is never consulted."""
    section = Section(key="s0", pages=None, blocks=(Block(key="b0", items=()),))

    def fabricated(page: str, row: int, item_id: int, block_key: str, *, span: int = 12):
        return Placement(
            item_version_id=uuid.UUID(int=item_id),
            section_key="s0",
            block_key=block_key,
            page=page,
            row=row,
            col=0,
            col_span=span,
            row_span=5,
            display={"unit": "story"},
        )

    def raw_severities(placements, page_count: int) -> list[tuple[str, str]]:
        rows = tuple(
            PlacementRow(
                item=str(p.item_version_id),
                section=p.section_key,
                block=p.block_key,
                page=p.page,
                row=p.row,
                col=p.col,
                span=p.col_span,
                rows=p.row_span,
                part=p.part,
                parts=p.parts,
                role=str(p.display.get("unit", "story")),
            )
            for p in placements
        )
        snapshot = PageSnapshot(
            rows=rows,
            page_count=page_count,
            rows_per_page=GEOM.rows_per_page(SPEC.leading_px),
            section_pages={section.key: section.pages},
            columns=GEOM.columns,
            content_width_px=GEOM.content_width_px,
            gutter_px=GEOM.gutter_px,
            notes=(),
        )
        return [(v.severity, v.code) for v in check(snapshot, type_spec=SPEC)]

    def enforce(placements, page_count: int):
        _enforce_contract(
            LayoutPlan(placements=tuple(placements), page_count=page_count),
            sections=[section],
            geometry=GEOM,
            type_spec=SPEC,
        )

    warn_only = (fabricated("A1", 6, 101, "b0"), fabricated("A2", 1, 102, "b1"))
    assert raw_severities(warn_only, 2) == [("warn", "page_fill")]
    enforce(warn_only, 2)  # an advisory fill note must not refuse the paper

    overlap = (
        fabricated("A1", 6, 103, "b0"),
        fabricated("A1", 8, 104, "b1"),
        fabricated("A2", 1, 105, "b2"),
    )
    assert raw_severities(overlap, 2) == [("error", "overlap"), ("warn", "page_fill")]
    with pytest.raises(PageContractError) as caught:
        enforce(overlap, 2)
    assert [(v.severity, v.code) for v in caught.value.violations] == [("error", "overlap")]

    narrow = (fabricated("A1", 6, 106, "b0", span=2),)
    assert raw_severities(narrow, 1) == [("error", "measure")]
    with pytest.raises(PageContractError) as caught_narrow:
        enforce(narrow, 1)
    assert [(v.severity, v.code) for v in caught_narrow.value.violations] == [("error", "measure")]


# --- First appearance follows the offered order -----------------------------------


def test_first_appearance_follows_the_offered_order() -> None:
    """Relation: items first appear in the order they were offered, section
    by section, block by block. Promise: `walk.walk_section` places a section
    "in its authored block order" and `place_story` walks items one reading
    unit at a time. Failure means the desk's priority order silently
    reshuffled — order is the only priority lever the shed has (§9)."""
    for seed in range(32):
        sections, spans, offered = synthetic_paper(seeded_rng(3000 + seed))
        plan = place_paper(sections, spans)
        first: list[uuid.UUID] = []
        for p in plan.placements:
            if p.item_version_id not in first:
                first.append(p.item_version_id)
        position = {item_id: at for at, item_id in enumerate(offered)}
        assert [position[x] for x in first] == sorted(position[x] for x in first), f"seed={seed}"


# --- Split stories — tiled bodies, linked parts -----------------------------------


def _units(plan) -> dict[tuple[uuid.UUID, str], list]:
    units: dict[tuple[uuid.UUID, str], list] = {}
    for p in plan.placements:
        units.setdefault((p.item_version_id, p.block_key), []).append(p)
    return units


def test_split_stories_partition_their_body_without_gap_or_repeat() -> None:
    """Relation: each printed unit's body ranges are numbered 1..n, agree on
    the total, and tile the body contiguously from block 0; a unit with no
    partial cut ends at its body's last block. Promise: "the split point is
    the last whole block that fits: no text is lost, none is printed twice"
    (`test_layout_split.py` docstring) and `walk_story`'s split-at-boundaries
    rule. Failure means text skipped, repeated, or ended early in silence."""
    for seed in range(32):
        sections, spans, _ = synthetic_paper(seeded_rng(3100 + seed))
        plan = place_paper(sections, spans)
        bodies = {
            item.item_version_id: len(item.blocks or ())
            for section in sections
            for block in section.blocks
            for item in block.items
        }
        partial = {c.item_version_id for c in plan.cuts if c.params.get("partial")}
        dropped = set(plan.dropped)
        for (item_id, _), parts in _units(plan).items():
            assert [p.part for p in parts] == list(range(1, len(parts) + 1)), f"seed={seed}"
            assert {p.parts for p in parts} == {len(parts)}, f"seed={seed}"
            assert parts[0].block_start == 0, f"seed={seed}"
            for previous, following in pairwise(parts):
                assert following.block_start == previous.block_end + 1, f"seed={seed}"
            if item_id not in partial and item_id not in dropped:
                assert parts[-1].block_end == bodies[item_id] - 1, f"seed={seed}"


@settings(max_examples=200, deadline=None)
@hypo_seed(20261213)
@given(biased_paper_specs)
def test_jump_pointers_link_parts_in_generated_multi_block_papers(spec) -> None:
    """Relation: the seeded linkage test below, over generated papers biased
    to >=2 blocks per section. Promise: `_number_parts` links by unit
    sequence, not adjacency. Failure means a jump line still names the
    neighbouring placement's page instead of the unit's next part."""
    sections, spans, _offered = build_paper(spec)
    plan = place_paper(sections, spans)
    for (item_id, block_key), parts in _units(plan).items():
        for previous, following in pairwise(parts):
            assert previous.continues_on_page == following.page, (
                f"spec={spec!r} unit={item_id}/{block_key} part {previous.part} "
                f"continues_on_page={previous.continues_on_page} next page={following.page}"
            )
            assert following.continued_from_page == previous.page, (
                f"spec={spec!r} unit={item_id}/{block_key} part {following.part} "
                f"continued_from_page={following.continued_from_page} prev page={previous.page}"
            )


def test_split_story_parts_are_linked_by_jump_pointers() -> None:
    # Regression: _number_parts once linked only adjacent placements, dropping
    # jump pointers when ADR-0019 drains a block tail at section end while a
    # neighbouring block prints first (seed=1014: part 1 on B1, part 2 on B2).
    """Relation: for a multi-part story, each part's `continues_on_page` is
    the next part's page and its `continued_from_page` is the previous
    part's. Promise: `walk_story` — a split story is "continued on the next
    page with a jump line" — and the pairwise linkage asserted in
    `test_layout_split.py`. Failure means the printed jump line sends the
    reader nowhere (or nowhere new) although the story continues."""
    for seed in range(1000, 1040):
        sections, spans, _ = synthetic_paper(seeded_rng(seed))
        plan = place_paper(sections, spans)
        for (item_id, block_key), parts in _units(plan).items():
            for previous, following in pairwise(parts):
                assert previous.continues_on_page == following.page, (
                    f"seed={seed} unit={item_id}/{block_key} part {previous.part} "
                    f"continues_on_page={previous.continues_on_page} next page={following.page}"
                )
                assert following.continued_from_page == previous.page, (
                    f"seed={seed} unit={item_id}/{block_key} part {following.part} "
                    f"continued_from_page={following.continued_from_page} prev page={previous.page}"
                )


# --- A contents line names a page still ahead -------------------------------------


def test_a_contents_line_names_the_later_page_its_story_prints_on() -> None:
    """Relation: a fabricated contents line (look `contents`) names the page
    where its story first prints in full — only when that page is ahead of
    the line. Same page: the line is not drawn. Earlier page: the line
    prints and keeps its row, naming nothing. Story nowhere: the line is
    not drawn. Promise: ADR-0045 §2 and the contents pass in
    `plan._number_parts` ("A pointer names a page the reader has not turned
    to yet"). The scoped walk material never composes a contents block, so
    placements are fabricated directly — the precedent is
    `test_composition_pointer.py`; this pins the same relation inside the
    metamorphic suite. Failure means the contents letter sends the reader
    to their own page, backwards to a turned page, or nowhere at all."""
    story_id = uuid.UUID(int=777001)

    def story(page: str) -> Placement:
        return Placement(
            item_version_id=story_id,
            section_key="front",
            block_key="main",
            page=page,
            row=6,
            col=0,
            col_span=12,
            row_span=10,
            display={"unit": "story"},
        )

    def contents(page: str) -> Placement:
        return Placement(
            item_version_id=story_id,
            section_key="front",
            block_key="inside",
            page=page,
            row=20,
            col=0,
            col_span=12,
            row_span=2,
            display={"look": "contents", "unit": "contents"},
        )

    def other(page: str) -> Placement:
        # A different item's placement, printed after the contents line: its
        # survival proves the line's branch *continued* the walk rather than
        # ending it, whichever way the line itself was decided.
        return Placement(
            item_version_id=uuid.UUID(int=777002),
            section_key="front",
            block_key="other",
            page=page,
            row=30,
            col=0,
            col_span=12,
            row_span=5,
            display={"unit": "story"},
        )

    def lines(placements) -> list[Placement]:
        return [p for p in placements if p.display.get("look") == "contents"]

    later = _number_parts((contents("A1"), story("A2")), set())
    assert len(lines(later)) == 1, "the contents line itself must print"
    assert lines(later)[0].display["pointer"] == "A2"
    assert lines(later)[0].display["unit"] == "contents", "the pointer augments, never replaces"
    assert all("pointer" not in p.display for p in later if p.display.get("unit") == "story")
    # Placement order in the walk does not decide the pointer; the pages do.
    reordered = _number_parts((story("A2"), contents("A1")), set())
    assert lines(reordered)[0].display["pointer"] == "A2"

    same = _number_parts((contents("A2"), story("A2")), set())
    assert lines(same) == [], "naming its own page is redundancy: the line is not drawn"
    assert len(same) == 1, "only the story remains"

    earlier = _number_parts((story("A1"), contents("A2"), other("A3")), set())
    assert len(lines(earlier)) == 1, "the entry itself is true, so the line keeps its row"
    assert "pointer" not in lines(earlier)[0].display, "a page already turned is never named"
    assert len(earlier) == 3, "placements after the line still print"

    nowhere = _number_parts((contents("A1"), other("A3")), set())
    assert lines(nowhere) == [], "a pointer whose story printed nowhere has no page to name"
    assert [p.block_key for p in nowhere] == ["other"], "the walk continues past the dropped line"

    # Page order is numeric, not textual: A10 follows A2 (the turned-page
    # case in `test_composition_pointer.py`, pinned here in the scoped suite).
    ten = _number_parts((contents("A2"), story("A10")), set())
    assert lines(ten)[0].display["pointer"] == "A10"
    turned = _number_parts((contents("A10"), story("A2"), other("A3")), set())
    assert len(lines(turned)) == 1 and "pointer" not in lines(turned)[0].display


# --- Locality, within-block form only ---------------------------------------------


def test_removing_an_item_leaves_earlier_blockmates_untouched() -> None:
    """Relation: in a single-block `place`, deleting one item does not move
    any placement of the items before it in that block. Promise:
    `walk_story.drain_block_tail` — "a story that ran onto another page
    finishes before its neighbour in the same block begins" — so within a
    block the walk is sequential over its prefix (no candidate choice, no
    cross-block drain). Failure means a desk muting one story silently
    reflows the stories above it in the same block. Not claimed across
    blocks or under `solve`, where the contract reflows by design."""
    for seed in range(24):
        rng = seeded_rng(3300 + seed)
        sections, _spans, _ = synthetic_paper(rng, n_sections=1)
        items = list(sections[0].blocks[0].items)
        if len(items) < 3:
            continue
        middle = len(items) // 2
        prefix = {item.item_version_id for item in items[:middle]}
        single = dataclasses.replace(sections[0], blocks=sections[0].blocks[:1])
        trimmed = dataclasses.replace(
            single,
            blocks=(
                dataclasses.replace(
                    single.blocks[0], items=tuple(items[:middle] + items[middle + 1 :])
                ),
            ),
        )

        def signature(plan, _prefix=prefix):
            return [
                (
                    p.item_version_id,
                    p.page,
                    p.row,
                    p.col,
                    p.col_span,
                    p.row_span,
                    p.block_start,
                    p.block_end,
                    p.part,
                    p.parts,
                )
                for p in plan.placements
                if p.item_version_id in _prefix
            ]

        before = signature(place_paper([single], [[GEOM.columns]]))
        after = signature(place_paper([trimmed], [[GEOM.columns]]))
        assert before == after, f"seed={seed} pages={sections[0].pages}"
