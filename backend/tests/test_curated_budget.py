"""A4: the anytime outer guard stops only at loop heads and never changes a budget-free run."""

from __future__ import annotations

import dataclasses
from typing import Any

from app.curated.flow import budget, fill_ladder
from app.curated.flow.book import compose as compose_book
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edition, make_plan
from tests.curated_editor_fixtures import facts as fact


def _paper(**overrides: Any):
    style = load_style()
    day = edition(fact("i1", kind="article", minutes=8), source_desks={"src1": "news"})
    plan = make_plan(day, cut_rule=style.body_cut, style=style)
    facts = {item.item_id: item for item in day.pool}
    return compose_book(
        style=style, plan=plan, facts=facts, frame_id="a4", judge=None, strict=True, **overrides
    )


def test_a_budget_that_is_never_hit_is_byte_identical_to_no_budget() -> None:
    plain = _paper()
    ample = _paper(deadline_s=3600.0)
    assert ample.model_dump_json() == plain.model_dump_json()
    assert not [one for one in ample.findings if one.code == "layout.budget_expired"]


def test_a_forced_budget_stops_at_loop_heads_and_states_the_expired_reason() -> None:
    plain = _paper()
    assert plain.pages
    with budget_clock(0.0):
        first = _paper(deadline_s=0.0)
        second = _paper(deadline_s=0.0)
    assert first.pages, "a paper is still whole under a forced budget"
    assert first.model_dump_json() == second.model_dump_json(), "a forced budget is deterministic"
    expired = [one for one in first.findings if one.code == "layout.budget_expired"]
    assert expired, "the guard must state its stop"
    stages = {str(one.params.get("stage")) for one in expired}
    assert {"walk", "fill"} & stages, stages
    assert all(isinstance(one.params.get("steps"), int) for one in expired)
    assert all(one.kind == "layout" for one in expired)
    # Every layout.* reason the walk already stated is still on the paper.
    assert any(
        one.kind == "layout" and one.code != "layout.budget_expired" for one in first.findings
    )


class budget_clock:
    """A constant clock for the forced-budget test."""

    def __init__(self, now: float) -> None:
        self.now = now

    def __enter__(self) -> None:
        self.old = budget._CLOCK
        budget._CLOCK = lambda: self.now

    def __exit__(self, *args: Any) -> None:
        budget._CLOCK = self.old


def test_the_fill_ladder_stops_at_the_window_start_not_mid_window(monkeypatch) -> None:
    """R10: a deadline inside a started window never keeps a below-target rung mid-scan."""
    from tests.test_curated_flow_fanout import PlainExecutor

    @dataclasses.dataclass
    class Dummy:
        size: int = 0
        printed_bodies: dict[str, Any] = dataclasses.field(default_factory=dict)

    def openings(style, paper, tried):
        return {} if tried else {"body": [1, 2, 3, 4]}

    shares = {1: 0.82, 2: 0.85, 3: 0.99, 4: 0.99}
    monkeypatch.setattr(fill_ladder, "_fill_openings", openings)
    monkeypatch.setattr(
        fill_ladder, "_fill_kept", lambda plan, before, after, moves, style: shares[after.size]
    )
    called: list[int] = []
    now = [0.0]
    paper_any: Any = Dummy(0, {"body": object()})

    def again(caps: Any) -> Any:
        end = int((caps or {"body": 0})["body"])
        called.append(end)
        if end == 1:
            now[0] = 10.0  # the deadline passes during the first rung of the window
        return Dummy(end)

    again_any: Any = again
    none_any: Any = None
    with budget.use(5.0, clock=lambda: now[0]) as active:
        caps, paper = fill_ladder._fill_settled(
            none_any,
            none_any,
            {"body": 0},
            paper_any,
            again_any,
            set(),
            executor=PlainExecutor(width=2),
        )
    chosen: Any = paper
    assert sorted(called) == [1, 2], "the whole started window is measured; the next is not"
    assert int(chosen.size) == 2 and caps["body"] == 2, "the best rung of the completed window"
    assert active is not None and active.reasons
    assert active.reasons[0].code == "layout.budget_expired"
    assert active.reasons[0].params == {"stage": "fill", "steps": 1}
