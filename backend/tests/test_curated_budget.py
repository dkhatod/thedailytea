"""A4: the anytime outer guard stops only at loop heads and never changes a budget-free run."""

from __future__ import annotations

import dataclasses
from types import SimpleNamespace
from typing import Any

from app.curated.contracts.common import Reason
from app.curated.flow import budget, candidate_walk, compose_settle, fill_ladder
from app.curated.flow.book import compose as compose_book
from app.curated.flow.choices import Candidate, Composed
from app.curated.flow.settle import settle_ends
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
    assert {"walk", "settle"} <= stages, stages
    assert stages <= {"walk", "settle", "fill"}, stages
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


def _expired(stage: str, steps: int) -> Reason:
    return Reason(
        kind="layout", code="layout.budget_expired", params={"stage": stage, "steps": int(steps)}
    )


def _day() -> tuple[Any, Any, dict[str, Any]]:
    """Style, editorial plan and facts: one small public day the guards can be driven on."""
    style = load_style()
    day = edition(fact("i1", kind="article", minutes=8), source_desks={"src1": "news"})
    plan = make_plan(day, cut_rule=style.body_cut, style=style)
    facts = {item.item_id: item for item in day.pool}
    return style, plan, facts


def test_the_arrangement_walk_stops_at_the_budget(monkeypatch: Any) -> None:
    style, plan, facts = _day()
    frame = style.frames[0]
    paper: Any = SimpleNamespace(scale_step=0.0, findings=[])
    composed: list[float] = []

    def compose_at(
        _style: Any, _candidate: Any, _facts: Any, _cuts: Any, _frame: Any, step: float
    ) -> Any:
        composed.append(step)
        return paper

    monkeypatch.setattr(
        candidate_walk, "candidates", lambda _plan, _style: [{"news": "a"}, {"news": "b"}]
    )
    with budget.use(0.0, clock=lambda: 0.0) as active:
        _best, tried = candidate_walk.arrangements(
            style, plan, facts, {}, frame, [1.0], compose_at, lambda *_a: 0.0, None
        )
    assert active is not None
    assert len(tried) == 1 and len(composed) == 1, "the second arrangement is never composed"
    assert active.reasons == [_expired("walk", 1)]


def test_the_template_walk_stops_at_the_budget(monkeypatch: Any) -> None:
    style, plan, facts = _day()
    frame = style.frames[0]
    candidate = Candidate({}, {}, {}, plan)
    paper: Any = SimpleNamespace(scale_step=0.0, findings=[])
    composed: list[float] = []

    def compose_at(
        _style: Any, _candidate: Any, _facts: Any, _cuts: Any, _frame: Any, step: float
    ) -> Any:
        composed.append(step)
        return paper

    monkeypatch.setattr(candidate_walk, "templates_for", lambda _plan: {"news": ("a", "b")})
    with budget.use(0.0, clock=lambda: 0.0) as active:
        chosen, out, _rank = candidate_walk.templates(
            style,
            plan,
            facts,
            {},
            frame,
            [1.0],
            compose_at,
            lambda *_a: 0.0,
            None,
            incumbent=(candidate, paper, (0.0, 0.0)),
        )
    assert active is not None
    assert composed == [], "no template is composed once the budget is expired"
    assert chosen is candidate and out is paper
    assert active.reasons == [_expired("walk", 0)]


def test_the_crowned_walk_stops_at_its_loop_head_on_the_budget() -> None:
    style, plan, facts = _day()
    frame = style.frames[0]
    candidate = Candidate({}, {}, {}, plan)
    paper: Any = SimpleNamespace(scale_step=0.0, findings=[])

    class Judge:
        def __call__(self, _paper: Any, _frame: Any) -> float:
            return 0.5

        def cast_pages(self, _paper: Any, _frame: Any) -> tuple[int, ...]:
            return ()

    judge = Judge()
    with budget.use(0.0, clock=lambda: 0.0) as active:
        chosen, out, _rank = candidate_walk.crowns(
            style,
            plan,
            facts,
            {},
            frame,
            [1.0],
            lambda *_a: paper,
            lambda *_a: 0.0,
            judge,
            incumbent=(candidate, paper, (0.5, 0.0, 0.4, 0.0, -0.1)),
        )
    assert active is not None
    assert chosen is candidate and out is paper
    assert active.reasons == [_expired("walk", 0)]


def test_each_crown_trial_is_guarded_at_the_loop_head() -> None:
    style, plan, facts = _day()
    frame = style.frames[0]
    candidate = Candidate({}, {}, {}, plan)
    paper: Any = SimpleNamespace(scale_step=0.0, findings=[])
    composed: list[float] = []

    def compose_at(
        _style: Any, _candidate: Any, _facts: Any, _cuts: Any, _frame: Any, step: float
    ) -> Any:
        composed.append(step)
        return paper

    def judge(_paper: Any, _frame: Any) -> float:
        return 0.5

    with budget.use(0.0, clock=lambda: 0.0) as active:
        found = candidate_walk.crown_one_page(
            style,
            plan,
            facts,
            {},
            frame,
            [1.0],
            compose_at,
            lambda *_a: 0.0,
            judge,
            candidate,
            {},
            {11: "i1", 12: "i2"},
            ("news",),
            lambda _paper, _frame: (11,),
            1,
            1.0,
        )
    assert active is not None
    assert found is None, "the second crown trial is never composed"
    assert len(composed) == 1
    assert active.reasons == [_expired("walk", 1)]


def test_the_scale_walk_stops_at_the_budget() -> None:
    style, plan, facts = _day()
    frame = style.frames[0]
    candidate = Candidate({}, {}, {}, plan)
    paper: Any = SimpleNamespace(scale_step=0.0, findings=[])
    steps: list[float] = []

    def compose_at(
        _style: Any, _candidate: Any, _facts: Any, _cuts: Any, _frame: Any, step: float
    ) -> Any:
        steps.append(step)
        return paper

    with budget.use(0.0, clock=lambda: 0.0) as active:
        out, step = candidate_walk.best_at(
            style, plan, facts, {}, frame, [1.0, 2.0], candidate, compose_at, lambda *_a: 0.0
        )
    assert active is not None
    assert steps == [1.0] and step == 1.0 and out is paper
    assert active.reasons == [_expired("walk", 1)]


def test_the_section_end_pass_stops_at_the_budget() -> None:
    class Paper:
        def __init__(self) -> None:
            self.printed_bodies: dict[str, Any] = {"body": object()}

    paper: Any = Paper()

    def again(_caps: Any) -> Any:
        raise AssertionError("a section end must not be recomposed after the budget")

    plan: Any = object()
    style: Any = object()
    with budget.use(0.0, clock=lambda: 0.0) as active:
        caps, out = settle_ends._section_ends(plan, {}, style, {"body": 3}, paper, again)
    assert active is not None
    assert caps == {"body": 3} and out is paper
    assert active.reasons == [_expired("settle", 0)]


def _settled_inputs() -> tuple[Any, Any, Any, Any]:
    """The settled winner of the public day: its plan, facts, style and winner."""
    style, plan, facts = _day()
    paper = compose_book(
        style=style, plan=plan, facts=facts, frame_id="a4", judge=None, strict=True
    )
    winner = Composed(paper=paper, candidate=Candidate({}, {}, {}, plan), step=0.0)
    return style, plan, facts, winner


def test_the_settle_pass_loop_stops_at_the_budget() -> None:
    style, plan, facts, winner = _settled_inputs()
    paper = winner.paper
    with budget.use(0.0, clock=lambda: 0.0) as active:
        compose_settle.settle_winner(
            plan=plan,
            variants=(),
            facts=facts,
            style=style,
            winner=winner,
            compose=lambda *_a, **_k: winner,
            pinned=lambda _plan, _winner, _caps: paper,
        )
    assert active is not None
    settle = [one for one in active.reasons if one.params.get("stage") == "settle"]
    assert settle == [_expired("settle", 1)]


def test_the_settle_drift_loop_stops_at_the_budget(monkeypatch: Any) -> None:
    style, plan, facts, winner = _settled_inputs()
    paper = winner.paper
    # The bound includes each feature, so emptying `pass_bound` leaves one pass (the guard
    # skips index 0) and makes the drift loop the only settle guard this paper can hit.
    monkeypatch.setattr(compose_settle.cut_trace, "pass_bound", lambda _plan, _facts: 0)
    with budget.use(0.0, clock=lambda: 0.0) as active:
        compose_settle.settle_winner(
            plan=plan,
            variants=(),
            facts=facts,
            style=style,
            winner=winner,
            compose=lambda *_a, **_k: winner,
            pinned=lambda _plan, _winner, _caps: paper,
            cut_ends={"i1": 9},
        )
    assert active is not None
    settle = [one for one in active.reasons if one.params.get("stage") == "settle"]
    assert settle == [_expired("settle", 0)]
