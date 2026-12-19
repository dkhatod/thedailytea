"""The walk declines an axis trial that would print the incumbent paper, and counts it.

Study curated-prune-2026-12-16 re-run on the levers-2 tree (five warm 16-source issues): the
declared axes emit 10 candidates per issue, 0 win, and 46/50 compose into the incumbent's printed
paper byte-for-byte (cover 10/10, score 36/36; lead 4/4 differ and lose). A candidate that shares
the incumbent's printed shape can never pass `search.accepts` (strictly greater own slot), so the
walk declines it before composing and still counts it in the allowance and `tried`.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from functools import wraps
from typing import Any

import pytest

from app.curated.contracts.common import Reason
from app.curated.contracts.style import AxisSpec
from app.curated.flow import axes, candidate_walk, settle
from app.curated.flow.choices import Candidate
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edition, make_plan
from tests.curated_editor_fixtures import facts as fact
from tests.test_curated_critic_fixture import FRAME, page, plan_of


class Base:
    """The editorial incumbent variant; its axis name matches no declared axis."""

    axis = "incumbent"

    def __init__(self, plan: Any) -> None:
        self.plan = plan
        self.reason = Reason(kind="layout", code="layout.lead", params={})
        self.lead_reason = self.reason


class SlotJudge:
    """A judge whose slot 8 improves only on the paper labeled `trial_paper`."""

    def __init__(self, trial_paper: Any) -> None:
        self.trial_paper = trial_paper
        self.calls = 0

    def __call__(self, paper: Any, _frame: Any) -> tuple[float, ...]:
        self.calls += 1
        slot8 = 1.0 if paper is self.trial_paper else 0.0
        return (1.0, 1.0, 1.0, 0.0, 1.0, 0.0, 0.0, slot8, 0.0, 1.0, 0.0)


def test_a_winning_axis_trial_is_still_composed_and_taken(monkeypatch: pytest.MonkeyPatch) -> None:
    """A trial that changes the printed shape and improves its slot still composes and wins."""
    style = load_style()
    day = edition(fact("i1", kind="article", minutes=8), source_desks={"src1": "news"})
    plan = make_plan(day, cut_rule=style.body_cut, style=style)
    facts = {item.item_id: item for item in day.pool}
    steps = (0.0, 0.5)
    incumbent_paper = plan_of([page(1)])
    trial_paper = plan_of([page(1), page(2)])
    axis = AxisSpec(name="form", source="plan_variant", reader="form", slot=8)

    def one_trial(**kwargs: Any) -> Any:
        trial = replace(kwargs["incumbent"], templates={"news": "still_hero"})
        return ((trial, axis),), ()

    composed: list[str] = []

    def compose_at(style: Any, candidate: Any, facts: Any, cuts: Any, frame: Any, step: float):
        composed.append(candidate.name())
        return trial_paper if candidate.templates else incumbent_paper

    def cost(*_args: Any) -> float:
        return 100.0

    monkeypatch.setattr(axes, "trials", one_trial)
    result = settle.arrange.walked(
        style=style,
        plan=plan,
        facts=facts,
        cuts={},
        frame=FRAME,
        steps=steps,
        compose_at=compose_at,
        cost=cost,
        judge=SlotJudge(trial_paper),
    )
    chosen = next(one for one in result.paper.findings if one.code == settle.arrange.CHOSEN)
    assert "still_hero" in str(chosen.params["name"]), chosen.params
    assert any("still_hero" in name for name in composed), composed
    assert len(composed) == len(steps) + 1, composed


def test_an_incumbent_reproducing_axis_trial_is_declined_and_counted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every budgeted trial shares the incumbent's printed shape: none composes, all count.

    Reverting the decline makes the walk call `search.rank` for each of the 3 budgeted trials: 8
    composes instead of 5 (five steps of the one arrangement) and 4 judge calls instead of 1.
    """
    style = load_style()
    day = edition(fact("i1", kind="article", minutes=8), source_desks={"src1": "news"})
    plan = make_plan(day, cut_rule=style.body_cut, style=style)
    facts = {item.item_id: item for item in day.pool}
    steps = tuple(style.fit.scale_steps)
    paper = plan_of([page(1)])

    trial_names: list[str] = []
    budgeted: list[int] = []
    notes_seen: list[Any] = []
    real_trials = axes.trials

    @wraps(real_trials)
    def capture(**kwargs: Any) -> Any:
        budgeted.append(kwargs["allowance"])
        trials, notes = real_trials(**kwargs)
        trial_names.extend(trial.name() for trial, _axis in trials)
        notes_seen.extend(notes)
        return trials, notes

    composed: Counter[str] = Counter()
    composes: list[tuple[str, float]] = []

    def compose_at(
        style: Any, candidate: Candidate, facts: Any, cuts: Any, frame: Any, step: float
    ):
        composed[candidate.name()] += 1
        composes.append((candidate.name(), step))
        return paper

    def cost(*_args: Any) -> float:
        return 100.0

    judge = SlotJudge(None)
    monkeypatch.setattr(axes, "trials", capture)
    result = settle.arrange.walked(
        style=style,
        plan=plan,
        facts=facts,
        cuts={},
        frame=FRAME,
        steps=steps,
        compose_at=compose_at,
        cost=cost,
        judge=judge,
        variants=(Base(plan),),
    )

    assert len(trial_names) == 3, trial_names
    assert budgeted == [3], budgeted
    assert len(composes) == len(steps), composes
    assert judge.calls == 1, judge.calls
    assert len(composed) == 1, composed

    chosen = next(one for one in result.paper.findings if one.code == settle.arrange.CHOSEN)
    tried = str(chosen.params["tried"]).split(",")
    assert tried[0] == next(iter(composed)), tried
    assert tried[1:] == trial_names, (tried, trial_names)

    score_notes = [one for one in notes_seen if one.params.get("axis") == "score"]
    assert len(score_notes) == 1, notes_seen
    assert score_notes[0].params["bound"] == 2, score_notes[0].params
    assert score_notes[0].params["tried"] == 2, score_notes[0].params


def test_printed_shape_names_every_candidate_field() -> None:
    """Every Candidate field is classified as read or ignored; a new field forces a decision."""
    from dataclasses import fields

    from app.curated.flow import paper_shape

    names = {one.name for one in fields(Candidate)}
    assert names - paper_shape.IGNORED_FIELDS == set(paper_shape.READ_FIELDS), names
    assert names >= paper_shape.IGNORED_FIELDS, paper_shape.IGNORED_FIELDS

    style = load_style()
    day = edition(fact("i1", kind="article", minutes=8), source_desks={"src1": "news"})
    plan = make_plan(day, cut_rule=style.body_cut, style=style)
    facts = {item.item_id: item for item in day.pool}
    offers = candidate_walk.candidates(plan, style)
    incumbent = Candidate(dict(offers[0]), {}, {}, plan)

    def alike(trial: Candidate) -> bool:
        return paper_shape.prints_alike(incumbent, trial, style, facts)

    assert alike(incumbent)
    # Unread by `book._compose_at`: arrangement map, an unread treatment domain, score record.
    assert alike(replace(incumbent, arrangements={"news": "brief_columns"}))
    assert alike(replace(incumbent, treatments={"score": "news_to_watching"}))
    assert alike(replace(incumbent, cover="quiet"))
    # Read by `book._compose_at`: plan, templates, crowns, a resolved cover, recipe, plate, reasons.
    assert not alike(replace(incumbent, plan=plan.model_copy(update={"lead": None})))
    assert not alike(replace(incumbent, templates={"news": "still_hero"}))
    assert not alike(replace(incumbent, crowns={1: "i1"}))
    assert not alike(replace(incumbent, cover="sections"))
    assert not alike(replace(incumbent, treatments={"recipe": "news.front"}))
    assert not alike(replace(incumbent, treatments={"immersive_plate": "i1:0"}))
    assert not alike(replace(incumbent, reasons=(Reason(kind="layout", code="x", params={}),)))
