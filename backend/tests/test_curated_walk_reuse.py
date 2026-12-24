"""The walk reuses what it already composed, and offers no arrangement that ties its default.

Study curated-prune-2026-12-16 re-run on the templates-pruned tree (five warm 16-source issues):

- `search.crowns` walks the winning candidate's scale again through `best_at`: 4/5 warm issues,
  five composes each, every one an exact `(frame, candidate, step)` duplicate of the arrangement
  walk's own compose (20/20). The incumbent paper already states the step it was composed at
  (`PagePlan.scale_step`), so the crown reuses it.
- `news:brief_columns` is a second arrangement offer that never wins (0/10 warm candidates; 0/12
  with the cold pool-filling issue 0), ties `default`'s whole rank tuple in 10/10 frame-candidates
  and prints the same papers. Pruning the offer is style data (`score.desk_options.news`).

Both prunes leave the editorial allowance where it was: the declined incumbent scale walk still
counts in `composed_calls` (docs/composition-engine-decisions.md, 14 December 2026: a budget
is an input, never a percentage of work performed).
"""

from __future__ import annotations

from collections import Counter
from functools import wraps
from typing import Any

import pytest

from app.curated.contracts.common import Reason
from app.curated.flow import axes, candidate_walk, settle
from app.curated.flow.page_templates import CROWNED_CAST
from app.curated.styles import load_style
from tests.curated_critic_fixture import FRAME, page, plan_of, text
from tests.curated_editor_fixtures import edition, make_plan
from tests.curated_editor_fixtures import facts as fact

STEPS = (0.0, 0.5, 1.0)
TIE_STEPS = (0.0, 0.5)
CROWN_CODE = "layout.desk_crowned"


class CastJudge:
    """A judge that names page 1 until the paper states a crown, so the reuse path runs.

    `rank` folds the judge's numbers into `(passing, -cost, *numbers[1:])`, so the cast penalty
    (`rank[4]`) is the judge's fourth number; a negative one opens `crowns`' incumbent step walk.
    """

    def __call__(self, _paper: Any, _frame: Any) -> tuple[float, ...]:
        return (0.5, 0.5, 0.5, -1.0)

    def cast_pages(self, paper: Any, _frame: Any) -> tuple[int, ...]:
        return () if any(one.code == CROWN_CODE for one in paper.findings) else (1,)


def _day() -> Any:
    style = load_style()
    day = edition(fact("i1", kind="article", minutes=8), source_desks={"src1": "news"})
    return style, day, make_plan(day, cut_rule=style.body_cut, style=style)


def test_the_walk_composes_no_candidate_at_a_step_it_composed_already(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The crown reuses the incumbent's composed step instead of recomposing its scale walk.

    The fake `compose_at` stamps each paper with the step it was asked for and `cost` makes the
    last step of the ladder cheapest, so `best_at` picks a non-first step. Reverting the reuse makes
    `crowns` compose the arrangement winner at every step again; reading the step wrongly reds
    the crown's own step assertion; deleting either budget credit reds the allowance.
    """
    style, day, plan = _day()
    facts = {item.item_id: item for item in day.pool}
    base = plan_of([page(1, [text(10, 10, group_id="page:desk:news", item_id="i1")])])
    crowned = base.model_copy(
        update={
            "findings": [Reason(kind="layout", code=CROWN_CODE, params={"page": 1, "desk": "news"})]
        }
    )
    seen: list[tuple[str, str, float]] = []
    allowance: list[int] = []
    seen_at_axes: list[int] = []
    real_trials = axes.trials

    @wraps(real_trials)
    def counting_trials(**kwargs: Any) -> Any:
        allowance.append(kwargs["allowance"])
        seen_at_axes.append(len(seen))
        return real_trials(**kwargs)

    def compose_at(style: Any, candidate: Any, facts: Any, cuts: Any, frame: Any, step: float):
        seen.append((frame.frame_id, candidate.identity(), step))
        paper = crowned if CROWNED_CAST in candidate.templates.values() else base
        return paper.model_copy(update={"scale_step": step})

    def cost(_paper: Any, step: float, *_rest: Any) -> float:
        return 1.0 if step == STEPS[-1] else 100.0

    monkeypatch.setattr(axes, "trials", counting_trials)
    composed = settle.arrange.walked(
        style=style,
        plan=plan,
        facts=facts,
        cuts={},
        frame=FRAME,
        steps=STEPS,
        compose_at=compose_at,
        cost=cost,
        judge=CastJudge(),
    )

    repeats = {key: count for key, count in Counter(seen).items() if count > 1}
    assert repeats == {}, f"the walk recomposed (frame, candidate, step) keys: {repeats}"
    assert composed.candidate is not None
    assert CROWNED_CAST in composed.candidate.templates.values(), composed.candidate
    assert composed.step == STEPS[-1], (composed.step, STEPS[-1])

    arrangements = len(candidate_walk.candidates(plan, style))
    declined = len(settle.arrangement_offer.arrangement_offers(plan, style)) - arrangements
    family = sum(len(names) for names in candidate_walk.templates_for(plan).values())
    counted = seen_at_axes[0] + (declined + family) * len(STEPS)
    expected = int((counted + len(STEPS)) * 0.10)  # the reused crown walk still counts
    assert allowance == [expected], (allowance, expected)


def test_the_tie_duplicate_arrangement_offer_is_not_offered_and_the_budget_holds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`news:brief_columns` ties the default arrangement and never wins; the offer is pruned.

    Reverting the change (restoring `brief_columns` in `score.desk_options.news`) makes the walk
    offer two arrangement maps and spend a second family of composes for the same paper and rank.
    """
    style, day, plan = _day()
    facts = {item.item_id: item for item in day.pool}
    paper = plan_of([page(1)])

    offers = settle.arrangement_offer.arrangement_offers(plan, style)
    walked_maps = candidate_walk.candidates(plan, style)
    assert any("brief_columns" in one.values() for one in offers), offers
    assert not any("brief_columns" in one.values() for one in walked_maps), walked_maps
    assert len(walked_maps) == 1, walked_maps

    counts: Counter[str] = Counter()
    allowance: list[int] = []
    real_trials = axes.trials

    @wraps(real_trials)
    def counting_trials(**kwargs: Any) -> Any:
        counts["composes_before_axes"] = counts["composes"]
        allowance.append(kwargs["allowance"])
        return real_trials(**kwargs)

    def compose_at(*_args: Any) -> Any:
        counts["composes"] += 1
        return paper

    def cost(*_args: Any) -> float:
        return 100.0

    def judge(_one: Any, _frame: Any) -> tuple[float, ...]:
        return (1.0, 1.0, 1.0, 0.0, 1.0)

    monkeypatch.setattr(axes, "trials", counting_trials)
    composed = settle.arrange.walked(
        style=style,
        plan=plan,
        facts=facts,
        cuts={},
        frame=FRAME,
        steps=TIE_STEPS,
        compose_at=compose_at,
        cost=cost,
        judge=judge,
    )
    family = sum(len(names) for names in candidate_walk.templates_for(plan).values())
    declined = len(offers) - len(walked_maps)
    expected = int((len(walked_maps) + declined + family) * len(TIE_STEPS) * 0.10)
    assert counts["composes_before_axes"] == len(walked_maps) * len(TIE_STEPS), counts
    assert allowance == [expected], (allowance, expected)
    chosen = next(one for one in composed.paper.findings if one.code == settle.arrange.CHOSEN)
    tried = str(chosen.params["tried"])
    assert "brief_columns" not in tried, tried
