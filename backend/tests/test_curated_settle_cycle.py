"""The settle stops on the richer paper when identical caps bring a paper round again.

GAP-74: the cycle mechanism exists in `compose_settle.settle_winner`, but the essays fixture
stopped oscillating (6 December), so no witness drove it. These tests script the pinned compose
itself: a rich paper A (two printed bodies) and a lean paper B (one) return under the same caps,
and the settle must choose A and state `layout.settle_cycle`. The stationary A->A control proves
an unchanged paper still settles without the cycle reason; the changed-caps control runs the same
A->B->A paper order with the cap moving once, and must not call it the same cycle.
"""

from __future__ import annotations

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
