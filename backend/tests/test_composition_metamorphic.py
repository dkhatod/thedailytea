"""Metamorphic relations for the composition negotiation walk.

The unit tests pin one paper at a time; these tests pin *relations* between
papers. Each test feeds seeded synthetic material through the real walk
(`place` / `solve` / `_place_once`, the same entry points as
`test_layout_pages.py`) and asserts one invariant the contract actually
promises, whatever the material:

- the edition ceiling is never exceeded, and ceiling loss is refused or
  stated as a structured cut — never silent (ADR-0121 §4; `plan._require_complete`);
- conservation: every offered item is placed (in parts) or cut, exactly once
  (`arrange.Cut` / `LayoutPlan` docstrings; `walk_state.Walk.cut`);
- determinism: the solve is a pure function, ties break by candidate index
  (`layout.py` module docstring; `plan._solve_once`);
- monotonicity: a larger ceiling or page budget never places fewer items
  (the ceiling only stops pages opening — `sheet.Paper.at_ceiling`);
- geometry: no overlaps, nothing leaves the page, reading order is page
  order (the page contract gate in `plan._enforce_contract`);
- split stories partition their body with no gap and no repeat, and a tail
  cut at the ceiling is marked `truncated` on its last part
  (`walk_story` module docstring; `plan._number_parts`);
- within one block, removing an item leaves earlier blockmates untouched:
  a story's tail finishes before its neighbour in the same block begins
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

Generators are `random.Random` with fixed seeds (Hypothesis is not a dev
dependency), so every case is reproducible and failures quote their seed.
"""

from __future__ import annotations

import dataclasses
import random
import uuid
from collections import Counter
from contextlib import suppress
from itertools import pairwise

from app.composition.arrange import CUT_MOVED_FOR_SPACE, CUT_UNPLACEABLE
from app.composition.errors import EditionPageLimitError
from app.composition.layout import Block, BlockItem, PageGeometry, Section, place, solve
from app.composition.plan import _place_once
from app.composition.typography import TypeSpec

SPEC = TypeSpec()
GEOM = PageGeometry()
WORDS = ["harbour", "council", "budget", "transit", "report", "residents"]
CASES = 40


def _rng(seed: int) -> random.Random:
    """Seeded, reproducible material — never cryptographic randomness."""
    return random.Random(seed)  # noqa: S311


def _text(words: int) -> str:
    return " ".join(WORDS[i % len(WORDS)] for i in range(words))


def _paper(
    rng: random.Random, *, n_sections: int | None = None
) -> tuple[list[Section], list[list[int]], list[uuid.UUID]]:
    """Seeded synthetic material: sections of blocks of story items.

    The shape mirrors `_story` in `test_layout_pages.py` (paragraph dicts,
    headline furniture), sized randomly so papers overflow budgets and split
    stories across pages. Item ids come from the seeded RNG, never uuid4.
    """
    count = n_sections or rng.randint(1, 3)
    sections: list[Section] = []
    offered: list[uuid.UUID] = []
    for si in range(count):
        blocks: list[Block] = []
        for bi in range(rng.randint(1, 3)):
            items: list[BlockItem] = []
            for _ in range(rng.randint(1, 6)):
                word_counts = [
                    rng.choice([10, 20, 30, 45, 60, 90, 130]) for _ in range(rng.randint(1, 4))
                ]
                body = tuple({"kind": "paragraph", "text": _text(n)} for n in word_counts)
                item = BlockItem(
                    item_version_id=uuid.UUID(int=rng.getrandbits(128)),
                    text="\n".join(block["text"] for block in body),
                    blocks=body,
                    title="A headline here" if rng.random() < 0.7 else None,
                    summary="A summary line" if rng.random() < 0.5 else None,
                    byline="A Reporter" if rng.random() < 0.5 else None,
                    source="The Wire",
                )
                items.append(item)
                offered.append(item.item_version_id)
            blocks.append(Block(key=f"s{si}b{bi}", items=tuple(items)))
        sections.append(Section(key=f"s{si}", pages=rng.choice([1, 2, None]), blocks=tuple(blocks)))
    spans = [[GEOM.columns] * len(section.blocks) for section in sections]
    return sections, spans, offered


def _place(sections: list[Section], spans: list[list[int]]):
    return place(sections=sections, geometry=GEOM, type_spec=SPEC, spans=spans, masthead=True)


def _place_once_at(sections: list[Section], spans: list[list[int]], *, ceiling: int):
    """The raw walk at a ceiling, before `place` refuses a partial paper."""
    return _place_once(
        sections=sections,
        geometry=GEOM,
        type_spec=SPEC,
        spans=spans,
        masthead=True,
        timezone=None,
        overflow=False,
        inside_rows=0,
    )


def _dynamic(sections: list[Section]) -> list[Section]:
    return [dataclasses.replace(section, pages=None) for section in sections]


def _conservation(plan, offered: list[uuid.UUID], *, where: str) -> None:
    placed = {p.item_version_id for p in plan.placements}
    dropped = set(plan.dropped)
    assert not placed & dropped, f"{where}: an item is both placed and dropped"
    assert placed | dropped == set(offered), (
        f"{where}: {len(set(offered) - placed - dropped)} offered items vanished, "
        f"{len((placed | dropped) - set(offered))} uninvited items appeared"
    )
    assert len(plan.dropped) == len(dropped), f"{where}: an item is dropped twice"
    cut_counts = Counter(cut.item_version_id for cut in plan.cuts if not cut.params.get("partial"))
    for item_id in dropped:
        assert cut_counts[item_id] == 1, f"{where}: dropped item has {cut_counts[item_id]} cuts"
    for cut in plan.cuts:
        if cut.params.get("partial"):
            assert cut.item_version_id in placed, f"{where}: partial cut never printed"
        else:
            assert cut.item_version_id not in placed, f"{where}: cut item also printed in full"


# --- The ceiling -----------------------------------------------------------


def test_the_returned_plan_never_exceeds_the_ceiling(page_ceiling) -> None:
    """Relation: for every ceiling, the walk's plan spends at most that many
    pages. Promise: `sheet.Paper.at_ceiling` / `new_page` returning None at
    the bound, and `plan._require_complete` refusing the partial paper.
    Failure means a page was opened past the edition cap — the reader would
    receive a paper larger than the desk's page budget (ADR-0120)."""
    for seed in range(16):
        sections, spans, _ = _paper(_rng(2000 + seed), n_sections=1)
        sections = _dynamic(sections)
        for ceiling in (1, 2, 3, 5):
            page_ceiling(ceiling)
            plan = _place_once_at(sections, spans, ceiling=ceiling)
            assert plan.page_count <= ceiling, f"seed={seed} ceiling={ceiling}"
            assert len({p.page for p in plan.placements}) <= ceiling, f"seed={seed}"


def test_the_public_walk_refuses_ceiling_loss_instead_of_printing_partly(page_ceiling) -> None:
    """Relation: `place` either raises `EditionPageLimitError` or returns a
    complete paper within the ceiling — never a paper that quietly lost
    stories at the ceiling. Promise: ADR-0051 as coded in
    `plan._require_complete` ("a reader must never receive an edition that
    quietly lost stories at the ceiling"). Failure means silent loss reached
    the reader."""
    for seed in range(20):
        sections, spans, _ = _paper(_rng(2100 + seed), n_sections=1)
        sections = _dynamic(sections)
        page_ceiling(2)
        try:
            plan = _place(sections, spans)
        except EditionPageLimitError:
            continue
        assert plan.page_count <= 2, f"seed={seed}"
        ceiling_cuts = [
            cut
            for cut in plan.cuts
            if cut.params.get("reason") == "ceiling" or cut.params.get("partial") is True
        ]
        assert not ceiling_cuts, f"seed={seed}: returned paper lost {ceiling_cuts}"


# --- Conservation and stated reasons ---------------------------------------


def test_every_offered_item_is_placed_or_cut_exactly_once() -> None:
    """Relation: across a full walk, offered == placed union dropped (disjoint),
    and each dropped item carries exactly one structured cut. Promise:
    `LayoutPlan` ("`dropped` names the items with no placement at all; `cuts`
    says why") and `Walk.cut`, which records the dropped item beside its cut.
    Failure means an item vanished from the paper with no Left-out record, or
    printed and was cut at once."""
    for seed in range(CASES):
        sections, spans, offered = _paper(_rng(1000 + seed))
        _conservation(_place(sections, spans), offered, where=f"seed={seed}")


def test_conservation_also_holds_when_the_ceiling_takes_the_tail(page_ceiling) -> None:
    """Relation: at the edition ceiling the same accounting holds — loss is
    cut (stated), never silent. Promise: `walk_state.open_page` reporting the
    ceiling reason and the strategies recording it via `Walk.cut`
    (`reason="ceiling"`, `partial=True` for a stopped tail). Failure means
    material past the cap disappeared with no reason the colophon can state
    (ADR-0121 §4)."""
    page_ceiling(2)
    for seed in range(20):
        sections, spans, offered = _paper(_rng(2200 + seed), n_sections=1)
        plan = _place_once_at(_dynamic(sections), spans, ceiling=2)
        _conservation(plan, offered, where=f"seed={seed}")


def test_every_cut_is_a_structured_reason_not_prose(page_ceiling) -> None:
    """Relation: every cut's code is one of the walk's two codes and its
    params name the section and block (plus why: reason, partial, or look).
    Promise: ADR-0121 §4 — every choice states `{kind, code, params}` naming
    the knob — and `arrange.Cut`, whose params carry block and part so the
    Left out page can name them. Failure means a loss the reader cannot be
    told about by name."""
    known = {CUT_MOVED_FOR_SPACE, CUT_UNPLACEABLE}
    page_ceiling(2)
    for seed in range(20):
        sections, spans, _ = _paper(_rng(2300 + seed), n_sections=1)
        plans = [_place_once_at(_dynamic(sections), spans, ceiling=2)]
        with suppress(EditionPageLimitError):
            # The refusal itself is asserted in the ceiling test above.
            plans.append(_place(sections, spans))
        for plan in plans:
            for cut in plan.cuts:
                assert cut.code in known, f"seed={seed} code={cut.code}"
                assert {"section", "block"} <= set(cut.params), f"seed={seed} params={cut.params}"
                assert {"reason", "partial", "look"} & set(cut.params), f"seed={seed} {cut.params}"


# --- Determinism -----------------------------------------------------------


def test_the_same_material_composes_to_the_same_plan() -> None:
    """Relation: identical material + style twice → identical plan, order
    and cuts included, through both `place` and `solve`. Promise: the solve
    is a pure function and "ties break by candidate index, so two hosts
    compose the same paper" (`layout.py` docstring). Failure means the paper
    depends on host, hash seed, or clock — the same edition recomposed would
    read differently."""
    for seed in range(20):
        sections, spans, _ = _paper(_rng(2400 + seed))
        assert _place(sections, spans) == _place(sections, spans), f"seed={seed} place"

        def solved(_sections=sections):
            return solve(sections=_sections, geometry=GEOM, type_spec=SPEC)

        assert solved() == solved(), f"seed={seed} solve"


# --- Monotonicity ----------------------------------------------------------


def test_raising_the_ceiling_never_reduces_the_placed_count(page_ceiling) -> None:
    """Relation: placed-item count is non-decreasing in the edition ceiling.
    Promise: the ceiling's only action is refusing to open a new page
    (`sheet.Paper.new_page` / `at_ceiling`); more pages can only give the
    same walk more room. Failure means a desk raising its page cap could
    lose a story it printed yesterday."""
    for seed in range(16):
        sections, spans, _ = _paper(_rng(2500 + seed), n_sections=1)
        sections = _dynamic(sections)
        counts = []
        for ceiling in (1, 2, 3, 5, 8):
            page_ceiling(ceiling)
            plan = _place_once_at(sections, spans, ceiling=ceiling)
            counts.append(len({p.item_version_id for p in plan.placements}))
        assert counts == sorted(counts), f"seed={seed} counts={counts}"


def test_a_paper_that_prints_at_a_ceiling_prints_at_any_larger_one(page_ceiling) -> None:
    """Relation: public `place` success is monotone in the ceiling — once a
    paper prints whole, a larger cap still prints it, placing at least as
    much. Promise: `_require_complete` refuses only plans that lost content
    at the ceiling, and raising the cap removes exactly that loss. Failure
    means raising the desk cap broke a paper that used to compose."""
    for seed in range(16):
        sections, spans, _ = _paper(_rng(2600 + seed), n_sections=1)
        sections = _dynamic(sections)
        outcomes: list[int | None] = []
        for ceiling in (1, 2, 3, 4, 6, 10):
            page_ceiling(ceiling)
            try:
                plan = _place(sections, spans)
                outcomes.append(len({p.item_version_id for p in plan.placements}))
            except EditionPageLimitError:
                outcomes.append(None)
        printed = [count for count in outcomes if count is not None]
        assert printed == sorted(printed), f"seed={seed} outcomes={outcomes}"
        first_printed = outcomes.index(printed[0]) if printed else len(outcomes)
        assert all(count is not None for count in outcomes[first_printed:]), (
            f"seed={seed} outcomes={outcomes}"
        )


def test_raising_a_section_budget_never_reduces_the_placed_count() -> None:
    """Relation: giving a section more pages (1 → 2 → dynamic) never places
    fewer of its items. Promise: `Section.pages` is a budget the section
    honours by shedding its weakest items (`walk.fit_section`); a larger
    budget sheds a subset. Failure means a desk granting a section another
    page could still lose a story to the shed."""
    for seed in range(16):
        sections, spans, _ = _paper(_rng(2700 + seed), n_sections=2)
        counts = []
        for pages in (1, 2, None):
            budgeted = [dataclasses.replace(sections[0], pages=pages), sections[1]]
            plan = _place(budgeted, spans)
            counts.append(
                len(
                    {
                        p.item_version_id
                        for p in plan.placements
                        if p.section_key == sections[0].key
                    }
                )
            )
        assert counts == sorted(counts), f"seed={seed} counts={counts}"


# --- Geometry and reading order --------------------------------------------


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
        sections, spans, _ = _paper(_rng(2800 + seed))
        plan = _place(sections, spans)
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
        sections, spans, _ = _paper(_rng(2900 + seed))
        plan = _place(sections, spans)
        taken: dict[tuple[str, int, int], uuid.UUID] = {}
        for p in plan.placements:
            assert p.row + p.row_span <= rows_per_page, f"seed={seed} {p.page} row overflow"
            assert p.col + p.col_span <= GEOM.columns, f"seed={seed} {p.page} col overflow"
            for row in range(p.row, p.row + p.row_span):
                for col in range(p.col, p.col + p.col_span):
                    cell = (p.page, row, col)
                    assert cell not in taken, f"seed={seed} cell {cell} shared"
                    taken[cell] = p.item_version_id


def test_first_appearance_follows_the_offered_order() -> None:
    """Relation: items first appear in the order they were offered, section
    by section, block by block. Promise: `walk.walk_section` places a section
    "in its authored block order" and `place_story` walks items one reading
    unit at a time. Failure means the desk's priority order silently
    reshuffled — order is the only priority lever the shed has (§9)."""
    for seed in range(32):
        sections, spans, offered = _paper(_rng(3000 + seed))
        plan = _place(sections, spans)
        first: list[uuid.UUID] = []
        for p in plan.placements:
            if p.item_version_id not in first:
                first.append(p.item_version_id)
        position = {item_id: at for at, item_id in enumerate(offered)}
        assert [position[x] for x in first] == sorted(position[x] for x in first), f"seed={seed}"


# --- Split stories -----------------------------------------------------------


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
        sections, spans, _ = _paper(_rng(3100 + seed))
        plan = _place(sections, spans)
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


def test_a_tail_cut_at_the_ceiling_is_marked_truncated_and_only_then(page_ceiling) -> None:
    """Relation: a partially printed item's last part carries
    `display.truncated`, and no other placement does. Promise: `plan._require_complete`'s
    partial cut and `_number_parts` marking the stopped unit's last part so
    "the page prints the cut rather than the story simply ending"
    (`plan.py`, page-contract §4). Failure means a story ends mid-body with
    nothing on the page saying so — or cries truncated when it is whole."""
    page_ceiling(2)
    partial_seen = 0
    for seed in range(20):
        sections, spans, _ = _paper(_rng(3200 + seed), n_sections=1)
        plan = _place_once_at(_dynamic(sections), spans, ceiling=2)
        partial = {c.item_version_id for c in plan.cuts if c.params.get("partial")}
        partial_seen += len(partial)
        for item_id in partial:
            mine = [p for p in plan.placements if p.item_version_id == item_id]
            assert mine and mine[-1].display.get("truncated"), f"seed={seed} unmarked tail"
        for p in plan.placements:
            if p.display.get("truncated"):
                assert p.item_version_id in partial, f"seed={seed} false truncation"
    assert partial_seen > 0, "no partial tail occurred; the relation was never exercised"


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
        sections, spans, _ = _paper(_rng(seed))
        plan = _place(sections, spans)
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


# --- Locality, within-block form only ---------------------------------------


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
        rng = _rng(3300 + seed)
        sections, _spans, _ = _paper(rng, n_sections=1)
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

        before = signature(_place([single], [[GEOM.columns]]))
        after = signature(_place([trimmed], [[GEOM.columns]]))
        assert before == after, f"seed={seed} pages={sections[0].pages}"
