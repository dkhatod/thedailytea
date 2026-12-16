"""Metamorphic relations for the paper's shape, whatever its material.

The unit tests pin one paper at a time; these tests pin *relations* between
papers. Each feeds seeded synthetic material from `tests.metamorphic_specs`
through the real walk and asserts one invariant the contract actually
promises, whatever the material:

- the edition ceiling is never exceeded, and ceiling loss is refused or
  stated as a structured cut — never silent (ADR-0121 §4; ADR-0051 as coded
  in `plan._require_complete`);
- conservation: every offered item is placed (in parts) or cut, exactly once
  (`arrange.Cut` / `LayoutPlan` docstrings; `walk_state.Walk.cut`);
- stated presentation: every placement carries `presented_as` (look, width,
  span, plus only the negotiation that fired, `walk.presented_display`);
- determinism: the solve is a pure function, ties break by candidate index
  (`layout.py` module docstring; `plan._solve_once`);
- monotonicity: a larger ceiling or page budget never places fewer items
  (the ceiling only stops pages opening — `sheet.Paper.at_ceiling`);
- a tail cut at the ceiling is marked `truncated` on its last part
  (`plan._require_complete`; `plan._number_parts`).

Order, linkage and page legality — reading order, first appearance, split
partitioning, jump and contents pointers, the contract gate, within-block
locality — are `test_composition_order.py`. The material builders and the
shared conservation check live in `tests.metamorphic_specs.py`.

Generators are `random.Random` with fixed seeds, and Hypothesis for the
conservation relation, so every case is reproducible.
"""

from __future__ import annotations

import dataclasses
import uuid
from contextlib import suppress

from hypothesis import assume, given, settings
from hypothesis import seed as hypo_seed

from app.composition.arrange import CUT_MOVED_FOR_SPACE, CUT_UNPLACEABLE
from app.composition.errors import EditionPageLimitError
from app.composition.layout import Block, BlockItem, Section, solve
from app.composition.looks import Resolution
from app.composition.walk import presented_display
from app.composition.widths import WidthResolution
from tests.metamorphic_specs import (
    GEOM,
    SPEC,
    assert_conservation,
    build_paper,
    dynamic_sections,
    paper_specs,
    place_once_at,
    place_paper,
    prose,
    seeded_rng,
    synthetic_paper,
)

# --- The ceiling — never exceeded, never silently lost ----------------------------


def test_the_returned_plan_never_exceeds_the_ceiling(page_ceiling) -> None:
    """Relation: for every ceiling, the walk's plan spends at most that many
    pages. Promise: `sheet.Paper.at_ceiling` / `new_page` returning None at
    the bound, and `plan._require_complete` refusing the partial paper.
    Failure means a page was opened past the edition cap — the reader would
    receive a paper larger than the desk's page budget (ADR-0120)."""
    for seed in range(16):
        sections, spans, _ = synthetic_paper(seeded_rng(2000 + seed), n_sections=1)
        sections = dynamic_sections(sections)
        for ceiling in (1, 2, 3, 5):
            page_ceiling(ceiling)
            plan = place_once_at(sections, spans, ceiling=ceiling)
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
        sections, spans, _ = synthetic_paper(seeded_rng(2100 + seed), n_sections=1)
        sections = dynamic_sections(sections)
        page_ceiling(2)
        try:
            plan = place_paper(sections, spans)
        except EditionPageLimitError:
            continue
        assert plan.page_count <= 2, f"seed={seed}"
        ceiling_cuts = [
            cut
            for cut in plan.cuts
            if cut.params.get("reason") == "ceiling" or cut.params.get("partial") is True
        ]
        assert not ceiling_cuts, f"seed={seed}: returned paper lost {ceiling_cuts}"


# --- Conservation -----------------------------------------------------------------


@settings(max_examples=100, deadline=None)
@hypo_seed(20261214)
@given(paper_specs)
def test_every_offered_item_is_placed_or_cut_exactly_once(spec) -> None:
    """Relation: across a full walk, offered == placed union dropped (disjoint),
    and each dropped item carries exactly one structured cut. Promise:
    `LayoutPlan` ("`dropped` names the items with no placement at all; `cuts`
    says why") and `Walk.cut`, which records the dropped item beside its cut.
    Failure means an item vanished from the paper with no Left-out record, or
    printed and was cut at once."""
    sections, spans, offered = build_paper(spec)
    try:
        assert_conservation(place_paper(sections, spans), offered, where=f"spec={spec!r}")
    except EditionPageLimitError:
        assume(False)


def test_conservation_also_holds_when_the_ceiling_takes_the_tail(page_ceiling) -> None:
    """Relation: at the edition ceiling the same accounting holds — loss is
    cut (stated), never silent. Promise: `walk_state.open_page` reporting the
    ceiling reason and the strategies recording it via `Walk.cut`
    (`reason="ceiling"`, `partial=True` for a stopped tail). Failure means
    material past the cap disappeared with no reason the colophon can state
    (ADR-0121 §4)."""
    page_ceiling(2)
    for seed in range(20):
        sections, spans, offered = synthetic_paper(seeded_rng(2200 + seed), n_sections=1)
        plan = place_once_at(dynamic_sections(sections), spans, ceiling=2)
        assert_conservation(plan, offered, where=f"seed={seed}")


# --- Every loss and every printed look is stated ----------------------------------


def test_every_cut_is_a_structured_reason_not_prose(page_ceiling) -> None:
    """Relation: every cut's code is one of the walk's two codes, its params
    name the exact section and block the item was offered in, and exactly one
    why travels with it — `reason` (moved for space) or `look` (unplaceable
    as that look) — so code and params can never disagree about which loss
    happened. Every placement likewise carries `presented_as` stating the
    look it printed at. Promise: ADR-0121 §4 — every choice states
    `{kind, code, params}` naming the parameter — and `arrange.Cut`, whose params
    carry block and part so the Left out page can name them. Failure means a
    loss (or a printed look) the reader cannot be told about by name, or
    told under the wrong section."""
    known = {CUT_MOVED_FOR_SPACE, CUT_UNPLACEABLE}
    page_ceiling(2)
    for seed in range(20):
        sections, spans, _ = synthetic_paper(seeded_rng(2300 + seed), n_sections=1)
        origin = {
            item.item_version_id: (section.key, block.key)
            for section in sections
            for block in section.blocks
            for item in block.items
        }
        plans = [place_once_at(dynamic_sections(sections), spans, ceiling=2)]
        with suppress(EditionPageLimitError):
            # The refusal itself is asserted in the ceiling test above.
            plans.append(place_paper(sections, spans))
        for plan in plans:
            for cut in plan.cuts:
                assert cut.code in known, f"seed={seed} code={cut.code}"
                assert {"section", "block"} <= set(cut.params), f"seed={seed} params={cut.params}"
                assert {"reason", "partial", "look"} & set(cut.params), f"seed={seed} {cut.params}"
                assert (cut.params["section"], cut.params["block"]) == origin[
                    cut.item_version_id
                ], f"seed={seed} params={cut.params} origin={origin[cut.item_version_id]}"
                assert ("look" in cut.params) != ("reason" in cut.params), (
                    f"seed={seed} exactly one why: {cut.params}"
                )
                if "look" in cut.params:
                    assert cut.code == CUT_UNPLACEABLE, f"seed={seed} {cut.code} {cut.params}"
                else:
                    assert cut.code == CUT_MOVED_FOR_SPACE, (
                        f"seed={seed} code={cut.code} {cut.params}"
                    )
                if cut.params.get("partial"):
                    assert cut.params["partial"] is True, f"seed={seed} {cut.params}"
                    assert "reason" in cut.params, f"seed={seed} partial without why"
            for placement in plan.placements:
                presented = placement.display.get("presented_as")
                assert isinstance(presented, dict), f"seed={seed} unstated placement {placement!r}"
                assert {"look", "width", "span"} <= set(presented), f"seed={seed} {presented}"
                assert presented["look"] == placement.display.get("look"), (
                    f"seed={seed} stated {presented} printed {placement.display.get('look')}"
                )
                # `look_because` appears only when a rule moved the look, and
                # a refusal is exactly the `unmet` move — no because, no refusal.
                assert ("look_because" in presented) == ("look_adjusted_from" in presented), (
                    f"seed={seed} {presented}"
                )
                if "look_refused" in presented:
                    assert presented.get("look_because") == "unmet", f"seed={seed} {presented}"


def test_presented_display_states_the_look_and_only_what_negotiated_it() -> None:
    """Relation: `presented_display` always states look/width/span, states a
    width exactly as authored (never `auto` for an authored width), and
    states each negotiation key only when its rule fired — a plain block
    stores nothing it does not need. Promise: `walk.presented_display`
    ("Two keys are always present ... The rest appear only when a rule moved
    something") and `Resolution.because` / `WidthResolution.because`.
    The seeded `synthetic_paper` material never negotiates (full-span bodied stories
    resolve plainly), so the mapping is pinned here at the `Resolution` it
    actually consumes; the next test proves the same facts end to end.
    Failure means the reader's "why here?" prints a negotiation that never
    happened — or cannot print the one that did."""
    plain = presented_display(
        Resolution(look="story", chosen_by="automatic"), WidthResolution(width=None), 12
    )
    assert plain == {"look": "story", "width": "auto", "span": 12}

    authored = presented_display(
        Resolution(look="story", chosen_by="reader"), WidthResolution(width="half", span=6), 6
    )
    assert authored == {"look": "story", "width": "half", "span": 6}

    narrowed = presented_display(
        Resolution(look="brief", chosen_by="reader", adjusted_from="story", because="too_narrow"),
        WidthResolution(width=None),
        4,
    )
    assert narrowed == {
        "look": "brief",
        "width": "auto",
        "span": 4,
        "look_adjusted_from": "story",
        "look_because": "too_narrow",
    }

    refused = presented_display(
        Resolution(
            look="line",
            chosen_by="reader",
            adjusted_from="story",
            because="unmet",
            missing=("body",),
            carries=("title",),
        ),
        WidthResolution(width=None),
        12,
    )
    assert refused == {
        "look": "line",
        "width": "auto",
        "span": 12,
        "look_adjusted_from": "story",
        "look_because": "unmet",
        "look_refused": {
            "kind": "device",
            "code": "look.unmet",
            "params": {
                "requested": "story",
                "look": "story",
                "adjusted_from": "story",
                "missing": ["body"],
                "has": ["title"],
                "subject": None,
            },
        },
    }

    width_moved = presented_display(
        Resolution(look="story", chosen_by="type_default"),
        WidthResolution(width="narrow", span=12, because="role"),
        12,
    )
    assert width_moved == {
        "look": "story",
        "width": "narrow",
        "span": 12,
        "width_because": "role",
    }


def test_a_negotiated_or_refused_look_is_stated_on_its_own_placement() -> None:
    """Relation: in an authored story block, a bodyless item narrows to a
    line and its own placement says `unmet` (wanted story, lacked body)
    while its bodied blockmate keeps the plain story facts; a narrow
    authored width prints `width_because: role`. Promise: `walk_section`'s
    per-item `presented_display` (`by_item` — a unit never carries its
    neighbour's negotiation). Failure means the fact is attributed to the
    neighbour, or the narrowing is silent."""
    body = prose(60)
    bodied = BlockItem(
        item_version_id=uuid.UUID(int=4101),
        text=body,
        blocks=({"kind": "paragraph", "text": body},),
        title="A headline here",
        summary="A summary line",
    )
    bodyless = BlockItem(
        item_version_id=uuid.UUID(int=4102),
        text="",
        blocks=(),
        title="A headline here",
    )
    section = Section(
        key="s0",
        pages=None,
        blocks=(Block(key="b0", items=(bodied, bodyless), look="story"),),
    )
    plan = place_paper([section], [[GEOM.columns]])
    by_item = {p.item_version_id: p for p in plan.placements}
    assert by_item[bodied.item_version_id].display["presented_as"] == {
        "look": "story",
        "width": "auto",
        "span": 12,
    }
    narrowed = by_item[bodyless.item_version_id]
    assert narrowed.display["presented_as"] == {
        "look": "line",
        "width": "auto",
        "span": 12,
        "look_adjusted_from": "story",
        "look_because": "unmet",
        "look_refused": {
            "kind": "device",
            "code": "look.unmet",
            "params": {
                "requested": "story",
                "look": "story",
                "adjusted_from": "story",
                "missing": ["body"],
                "has": ["title"],
                "subject": None,
            },
        },
    }

    narrow = Section(
        key="s0",
        pages=None,
        blocks=(Block(key="b0", items=(bodied,), look="story", width="narrow"),),
    )
    narrow_plan = place_paper([narrow], [[GEOM.columns]])
    assert narrow_plan.placements[0].display["presented_as"] == {
        "look": "story",
        "width": "narrow",
        "span": 12,
        "width_because": "role",
    }


# --- Determinism ------------------------------------------------------------------


def test_the_same_material_composes_to_the_same_plan() -> None:
    """Relation: identical material + style twice → identical plan, order
    and cuts included, through both `place` and `solve`. Promise: the solve
    is a pure function and "ties break by candidate index, so two hosts
    compose the same paper" (`layout.py` docstring). Failure means the paper
    depends on host, hash seed, or clock — the same edition recomposed would
    read differently."""
    for seed in range(20):
        sections, spans, _ = synthetic_paper(seeded_rng(2400 + seed))
        assert place_paper(sections, spans) == place_paper(sections, spans), f"seed={seed} place"

        def solved(_sections=sections):
            return solve(sections=_sections, geometry=GEOM, type_spec=SPEC)

        assert solved() == solved(), f"seed={seed} solve"


# --- Monotonicity in the ceiling and in a section budget --------------------------


def test_raising_the_ceiling_never_reduces_the_placed_count(page_ceiling) -> None:
    """Relation: placed-item count is non-decreasing in the edition ceiling.
    Promise: the ceiling's only action is refusing to open a new page
    (`sheet.Paper.new_page` / `at_ceiling`); more pages can only give the
    same walk more room. Failure means a desk raising its page cap could
    lose a story it printed yesterday."""
    for seed in range(16):
        sections, spans, _ = synthetic_paper(seeded_rng(2500 + seed), n_sections=1)
        sections = dynamic_sections(sections)
        counts = []
        for ceiling in (1, 2, 3, 5, 8):
            page_ceiling(ceiling)
            plan = place_once_at(sections, spans, ceiling=ceiling)
            counts.append(len({p.item_version_id for p in plan.placements}))
        assert counts == sorted(counts), f"seed={seed} counts={counts}"


def test_a_paper_that_prints_at_a_ceiling_prints_at_any_larger_one(page_ceiling) -> None:
    """Relation: public `place` success is monotone in the ceiling — once a
    paper prints whole, a larger cap still prints it, placing at least as
    much. Promise: `_require_complete` refuses only plans that lost content
    at the ceiling, and raising the cap removes exactly that loss. Failure
    means raising the desk cap broke a paper that used to compose."""
    for seed in range(16):
        sections, spans, _ = synthetic_paper(seeded_rng(2600 + seed), n_sections=1)
        sections = dynamic_sections(sections)
        outcomes: list[int | None] = []
        for ceiling in (1, 2, 3, 4, 6, 10):
            page_ceiling(ceiling)
            try:
                plan = place_paper(sections, spans)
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
        sections, spans, _ = synthetic_paper(seeded_rng(2700 + seed), n_sections=2)
        counts = []
        for pages in (1, 2, None):
            budgeted = [dataclasses.replace(sections[0], pages=pages), sections[1]]
            plan = place_paper(budgeted, spans)
            placed_in_first = {
                p.item_version_id for p in plan.placements if p.section_key == sections[0].key
            }
            counts.append(len(placed_in_first))
        assert counts == sorted(counts), f"seed={seed} counts={counts}"


# --- A stopped tail says so -------------------------------------------------------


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
        sections, spans, _ = synthetic_paper(seeded_rng(3200 + seed), n_sections=1)
        plan = place_once_at(dynamic_sections(sections), spans, ceiling=2)
        partial = {c.item_version_id for c in plan.cuts if c.params.get("partial")}
        partial_seen += len(partial)
        for item_id in partial:
            mine = [p for p in plan.placements if p.item_version_id == item_id]
            assert mine and mine[-1].display.get("truncated"), f"seed={seed} unmarked tail"
        for p in plan.placements:
            if p.display.get("truncated"):
                assert p.item_version_id in partial, f"seed={seed} false truncation"
    assert partial_seen > 0, "no partial tail occurred; the relation was never exercised"
