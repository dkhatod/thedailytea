"""The settle stops on the richer paper when identical caps bring a paper round again.

GAP-74: the cycle mechanism exists in `compose_settle.settle_winner`, but the essays fixture
stopped oscillating (6 December), so no witness drove it. These tests script the pinned compose
itself: a rich paper A (two printed bodies) and a lean paper B (one) return under the same caps,
and the settle must choose A and state `layout.settle_cycle`. The stationary A->A control proves
an unchanged paper still settles without the cycle reason; the changed-caps control runs the same
A->B->A paper order with the cap moving once, and must not call it the same cycle.
"""

from __future__ import annotations

import gc
import weakref
from types import SimpleNamespace
from typing import Any

from app.curated.contracts.page_plan import PagePlan
from app.curated.flow import compose_settle, cut_trace
from app.curated.flow.choices import Candidate, Composed
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts, with_a_stated_break

STYLE = load_style()
ITEM = "a0"
OTHER = "a1"


def _plan() -> tuple[Any, dict[str, Any]]:
    """A real editorial plan with one cut feature and a ledger that holds a printed figure."""
    item = with_a_stated_break(facts(ITEM, minutes=8, words=600, ways=3, source=ITEM))
    plan = edit(edition(item, source_desks={ITEM: "news"}), style=STYLE)
    found = cut_trace.numbers(plan, {ITEM: item}, STYLE, "a4")
    ledger = plan.ledger.model_copy(update={"numbers": {**plan.ledger.numbers, **found}})
    plan = plan.model_copy(update={"ledger": ledger})
    feature = plan.features[0]
    assert feature.cut is not None and feature.cut.endings, "the fixture needs ordered endings"
    return plan, {ITEM: item}


def _body(item_id: str, *, end_block: int = 13, body_words: int = 200) -> Any:
    return SimpleNamespace(
        item_id=item_id,
        frame_id="a4",
        cut_id=f"cut-{item_id}-{end_block}",
        end_block=end_block,
        body_words=body_words,
        label_key="",
        printed_number=SimpleNamespace(value=1),
        total_number=SimpleNamespace(value=2),
        cut=SimpleNamespace(endings=(end_block,)),
    )


def _paper(*item_ids: str, end_block: int = 13, body_words: int = 200) -> Any:
    """One printed paper with the named bodies; their count is the paper's richness."""
    bodies = {
        item_id: _body(item_id, end_block=end_block, body_words=body_words) for item_id in item_ids
    }
    page = SimpleNamespace(n=1, primitives=[], section="body", role="body")
    return PagePlan.model_construct(
        edition_id="cycle",
        frame_id="a4",
        pages=[page],
        printed_bodies=bodies,
        scale_step=0.0,
        findings=[],
    )


def _winner(plan: Any, paper: Any) -> Composed:
    return Composed(paper=paper, candidate=Candidate({}, {}, {}, plan), step=0.0)


def _cycle_codes(paper: Any) -> list[Any]:
    return [one for one in paper.findings if one.code == "layout.settle_cycle"]


def test_a_revisited_paper_under_identical_caps_settles_on_the_richer_one_and_says_so() -> None:
    plan, fact_map = _plan()
    rich = _paper(ITEM, OTHER)
    lean = _paper(ITEM)
    script = [lean, rich, lean]
    seen: list[Any] = []

    def pinned(_plan: Any, _winner: Any, caps: Any) -> Any:
        paper = script[len(seen)]
        seen.append((dict(caps), len(paper.printed_bodies)))
        return paper

    kept = compose_settle.settle_winner(
        plan=plan,
        variants=(),
        facts=fact_map,
        style=STYLE,
        winner=_winner(plan, rich),
        compose=lambda *_a, **_k: _winner(plan, rich),
        pinned=pinned,
        cut_ends={ITEM: 13},
    )
    assert len(kept.printed_bodies) == 2, "the richer valid paper wins the cycle"
    assert set(kept.printed_bodies) == {ITEM, OTHER}
    assert seen[:3] == [({ITEM: 13}, 1), ({ITEM: 13}, 2), ({ITEM: 13}, 1)], seen
    assert len(seen) == 3, "the cycle stops at the revisit instead of running out the bound"
    cycles = _cycle_codes(kept)
    assert len(cycles) == 1, [one.code for one in kept.findings]
    assert cycles[0].kind == "layout"
    assert cycles[0].params == {"bodies": 2}


def test_a_stationary_paper_settles_without_a_cycle_reason() -> None:
    plan, fact_map = _plan()
    stable = _paper(ITEM, OTHER)
    calls: list[int] = []

    def pinned(_plan: Any, _winner: Any, _caps: Any) -> Any:
        calls.append(1)
        return stable

    kept = compose_settle.settle_winner(
        plan=plan,
        variants=(),
        facts=fact_map,
        style=STYLE,
        winner=_winner(plan, stable),
        compose=lambda *_a, **_k: _winner(plan, stable),
        pinned=pinned,
        cut_ends={ITEM: 13},
    )
    assert len(kept.printed_bodies) == 2
    assert len(calls) == 1, "the A->A control is stable on its first pass"
    assert not _cycle_codes(kept)


def test_settle_drops_a_leaner_pass_paper_instead_of_retaining_every_visited_plan() -> None:
    plan, fact_map = _plan()
    rich = _paper(ITEM, OTHER)
    lean = _paper(ITEM)
    references: list[Any] = []
    checked: list[bool] = []

    def pinned(_plan: Any, _winner: Any, _caps: Any) -> Any:
        paper = rich if len(references) in (0, 2) else _paper(ITEM)
        references.append(weakref.ref(paper))
        return paper

    def critique(paper: Any) -> Any:
        gc.collect()
        checked.append(references[1]() is None)
        return paper

    kept = compose_settle.settle_winner(
        plan=plan,
        variants=(),
        facts=fact_map,
        style=STYLE,
        winner=_winner(plan, lean),
        compose=lambda *_a, **_k: _winner(plan, rich),
        pinned=pinned,
        cut_ends={ITEM: 13},
        critique=critique,
    )
    assert checked == [True], "the settle retained a leaner full PagePlan after a richer pass"
    assert len(kept.printed_bodies) == 2
    assert len(_cycle_codes(kept)) == 1


def test_a_cycle_tie_keeps_the_first_richest_paper() -> None:
    plan, fact_map = _plan()
    first = _paper(ITEM, OTHER)
    second = _paper(ITEM, "a2")
    lean = _paper(ITEM)
    script = [first, second, lean, second]
    seen: list[Any] = []

    def pinned(_plan: Any, _winner: Any, _caps: Any) -> Any:
        paper = script[len(seen)]
        seen.append(paper)
        return paper

    kept = compose_settle.settle_winner(
        plan=plan,
        variants=(),
        facts=fact_map,
        style=STYLE,
        winner=_winner(plan, lean),
        compose=lambda *_a, **_k: _winner(plan, first),
        pinned=pinned,
        cut_ends={ITEM: 13},
    )
    assert set(kept.printed_bodies) == {ITEM, OTHER}, (
        "a richness tie must keep the first paper in visit order"
    )
    assert len(_cycle_codes(kept)) == 1


def test_a_cycle_after_caps_return_recomposes_the_archived_richest_paper() -> None:
    plan, fact_map = _plan()
    rich12 = _paper(ITEM, OTHER, end_block=12)
    lean13 = _paper(ITEM, end_block=13)
    other13 = _paper(ITEM, "a2", end_block=13)
    script = [rich12, lean13, other13, lean13, other13]
    seen: list[Any] = []

    def pinned(_plan: Any, _winner: Any, caps: Any) -> Any:
        if len(seen) == len(script):
            return rich12
        paper = script[len(seen)]
        seen.append((dict(caps), paper))
        return paper

    kept = compose_settle.settle_winner(
        plan=plan,
        variants=(),
        facts=fact_map,
        style=STYLE,
        winner=_winner(plan, lean13),
        compose=lambda *_a, **_k: _winner(plan, rich12),
        pinned=pinned,
        cut_ends={ITEM: 13},
    )
    assert set(kept.printed_bodies) == {ITEM, OTHER}
    assert kept.printed_bodies[ITEM].end_block == 12
    assert len(_cycle_codes(kept)) == 1


def test_a_caps_return_replay_passes_through_the_badness_floor_guard() -> None:
    plan, fact_map = _plan()
    rich12 = _paper(ITEM, OTHER, end_block=12)
    lean13 = _paper(ITEM, end_block=13)
    other13 = _paper(ITEM, "a2", end_block=13)
    refused = _paper(ITEM, OTHER, end_block=12)
    script = [rich12, lean13, other13, lean13, other13]
    seen: list[Any] = []

    def pinned(_plan: Any, _winner: Any, caps: Any) -> Any:
        if len(seen) == len(script):
            return refused
        paper = script[len(seen)]
        seen.append((dict(caps), paper))
        return paper

    style = STYLE.model_copy(update={"fit": STYLE.fit.model_copy(update={"badness_floor": 100.0})})
    kept = compose_settle.settle_winner(
        plan=plan,
        variants=(),
        facts=fact_map,
        style=style,
        winner=_winner(plan, lean13),
        compose=lambda *_a, **_k: _winner(plan, rich12),
        pinned=pinned,
        cut_ends={ITEM: 13},
        badness=lambda paper: 500.0 if paper is refused else 10.0,
    )
    refusal = [one for one in kept.findings if one.code == "critic.badness_floor"]
    assert len(refusal) == 1, [one.code for one in kept.findings]
    assert refusal[0].kind == "critic"
    assert refusal[0].params == {"badness": 500.0, "floor": 100.0}
    assert set(kept.printed_bodies) == {ITEM, "a2"}
    assert kept.printed_bodies[ITEM].end_block == 13


def test_changed_caps_are_not_classified_as_the_same_cycle() -> None:
    plan, fact_map = _plan()
    rich = _paper(ITEM, OTHER, end_block=13)
    lean = _paper(ITEM, end_block=13)
    script = [rich, lean, rich, rich]
    seen: list[tuple[Any, int]] = []

    def pinned(_plan: Any, _winner: Any, caps: Any) -> Any:
        paper = script[len(seen)]
        seen.append((dict(caps), len(paper.printed_bodies)))
        return paper

    kept = compose_settle.settle_winner(
        plan=plan,
        variants=(),
        facts=fact_map,
        style=STYLE,
        winner=_winner(plan, lean),
        compose=lambda *_a, **_k: _winner(plan, rich),
        pinned=pinned,
        cut_ends={ITEM: 12},
    )
    assert seen[0] == ({ITEM: 12}, 2), "the first paper is composed under the stated cap"
    assert seen[1][0] == {ITEM: 13}, "the written-back end moves the cap before the revisit"
    assert len(kept.printed_bodies) == 2, "the settle still ends on the richer paper"
    assert not _cycle_codes(kept), "a paper first seen under another cap is not this cycle"
    assert len(seen) == 4, seen
