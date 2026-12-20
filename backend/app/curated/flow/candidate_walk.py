"""The bounded, greedy walk over one-judge candidates (design §3.3).

This module owns the search bodies: one axis at a time, one compose per option, incumbent
carried forward. `arrange.py` orchestrates the axes and keeps thin aliases for callers that
learned these helpers before the walk moved. Nothing here draws or imports the critic: the
caller hands in a judge and a cost function.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from . import budget
from .choices import Candidate
from .crown_rules import cast_desks, crown_pins, stated_a_crown
from .page_templates import CROWNED_CAST
from .settle.arrangement_offer import candidates
from .template_offers import template_offers, templates_for  # noqa: F401 - re-exported for arrange

Score = float | tuple[float, ...]
Rank = tuple[float, ...]
Judge = Callable[[PagePlan, Frame], Score]
ComposeAt = Callable[
    [Style, Candidate, Mapping[str, ItemFacts], Mapping[str, Cut], Frame, float], PagePlan
]

#: Rank positions protected by D3: pass share, entry, clarity, minus cast penalty.
FIRST_TIER = (0, 2, 3, 4)
#: Rank positions whose change is reported but does not veto a new axis.
DIAGNOSTIC = {5: "holes", 6: "zigzags", 7: "counter"}
COST = 1
SEQUENCE = 10
COST_TOLERANCE = 1.10


def _numbers(one: Score) -> Rank:
    return tuple(one) if isinstance(one, tuple) else (one,)


def _at(rank: Rank, index: int) -> float:
    return float(rank[index]) if len(rank) > index else 0.0


def accepts(incumbent: Rank, trial: Rank, *, slot: int) -> bool:
    """D3: no first-tier key worsens, own key improves, edition cost within +10%.

    Sequence cost is a whole-paper key: it must not worsen while a new axis wins. Hole,
    zigzag and counter are diagnostics, not vetoes.
    """
    if any(_at(trial, index) < _at(incumbent, index) for index in FIRST_TIER):
        return False
    if _at(trial, slot) <= _at(incumbent, slot):
        return False
    if _at(trial, SEQUENCE) < _at(incumbent, SEQUENCE):
        return False
    incumbent_cost, trial_cost = -_at(incumbent, COST), -_at(trial, COST)
    return trial_cost <= incumbent_cost * COST_TOLERANCE + 1e-9


def diagnostics(incumbent: Rank, trial: Rank) -> dict[str, float]:
    """The finer keys a guarded acceptance did not protect, as scalar reason params."""
    return {
        name: round(_at(trial, index) - _at(incumbent, index), 4)
        for index, name in DIAGNOSTIC.items()
    }


def arrangements(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    compose_at: ComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
    judge: Judge | None,
    *,
    reasons: tuple[Reason, ...] = (),
) -> tuple[tuple[Candidate, PagePlan, Rank], list[str]]:
    """The arrangement map that ranks best, its paper, and every name tried."""
    best: tuple[Candidate, PagePlan, Rank] | None = None
    tried: list[str] = []
    for arrangement in candidates(plan, style):
        if best is not None and budget.should_stop("walk", len(tried)):
            break
        candidate = Candidate(dict(arrangement), {}, {}, plan, reasons=reasons)
        tried.append(candidate.name())
        composed, candidate_rank = rank(
            style, plan, facts, cuts, frame, steps, compose_at, cost, judge, candidate
        )
        if best is None or candidate_rank > best[2]:
            best = (candidate, composed, candidate_rank)
    if best is None:  # pragma: no cover - `candidates` is never empty
        raise ValueError("no arrangement to choose from")
    return best, tried


def templates(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    compose_at: ComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
    judge: Judge | None,
    *,
    incumbent: tuple[Candidate, PagePlan, Rank],
    offers: Mapping[str, Sequence[str]] | None = None,
) -> tuple[Candidate, PagePlan, Rank]:
    """The templates that beat the first fit, one department at a time.

    `offers` is `flow/template_offers.py::template_offers`: the per-desk names that can actually
    change the printed page. When the caller passes none (a direct caller building an
    incumbent by hand), the format's whole order is tried as before.
    """
    candidate, composed, candidate_rank = incumbent
    chosen: Mapping[str, str] = {}
    tried = 0
    for desk, names in (templates_for(plan) if offers is None else offers).items():
        for name in names:
            if budget.should_stop("walk", tried):
                return candidate, composed, candidate_rank
            if name == chosen.get(desk):
                continue
            tried += 1
            trial = Candidate(
                candidate.arrangements,
                {**chosen, desk: name},
                {},
                candidate.plan,
                candidate.cover,
                candidate.reasons,
            )
            paper, trial_rank = rank(
                style, plan, facts, cuts, frame, steps, compose_at, cost, judge, trial
            )
            if trial_rank > candidate_rank:
                chosen, composed, candidate_rank, candidate = (
                    trial.templates,
                    paper,
                    trial_rank,
                    trial,
                )
    return candidate, composed, candidate_rank


def crowns(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    compose_at: ComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
    judge: Judge | None,
    *,
    incumbent: tuple[Candidate, PagePlan, Rank],
    template_desks: Sequence[str] | None = None,
    reused: Callable[[int], None] | None = None,
) -> tuple[Candidate, PagePlan, Rank]:
    """Crown each judged cast page; keep the best-ranked trial that clears the floor.

    The incumbent paper already states the scale it won at (`PagePlan.scale_step`): the family
    before this one chose it by walking every step of the ladder on this very candidate, so
    `best_at` would compose the same `(frame, candidate, step)` keys a second time. `reused`
    reports the walks this call declined, so the caller's allowance denominator keeps its bound
    (`arrange.walked`; docs/decisions.md, 14 December 2026).
    """
    candidate, composed, candidate_rank = incumbent
    searchable = tuple(template_desks) if template_desks is not None else tuple(templates_for(plan))
    measure = getattr(judge, "cast_pages", None) if judge is not None else None
    if judge is None or measure is None or len(candidate_rank) < 5 or candidate_rank[4] >= 0:
        return candidate, composed, candidate_rank
    step = composed.scale_step
    if reused is not None:
        reused(len(steps))
    accepted: dict[str, dict[int, str]] = {}
    while True:
        if budget.should_stop("walk", 0):
            return candidate, composed, candidate_rank
        named = tuple(measure(composed, frame))
        pins = crown_pins(composed, named)
        desks = [one for one in cast_desks(composed, pins) if one in searchable]
        if not pins or not desks:
            return candidate, composed, candidate_rank
        step_paper = crown_one_page(
            style,
            plan,
            facts,
            cuts,
            frame,
            steps,
            compose_at,
            cost,
            judge,
            candidate,
            accepted,
            pins,
            desks,
            measure,
            len(named),
            step,
            floor_rank=candidate_rank,
        )
        if step_paper is None:
            return candidate, composed, candidate_rank
        candidate, composed, candidate_rank, accepted = step_paper


def crown_one_page(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    compose_at: ComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
    judge: Judge,
    candidate: Candidate,
    accepted: dict[str, dict[int, str]],
    pins: Mapping[int, str],
    desks: Sequence[str],
    measure: Callable[[PagePlan, Frame], Sequence[int]],
    named: int,
    step: float,
    *,
    floor_rank: Rank | None = None,
) -> tuple[Candidate, PagePlan, Rank, dict[str, dict[int, str]]] | None:
    """The best-ranked crown that clears its judged page without buying it with a spread.

    The owner's floor ruling (19 November, capture c6006dd9): a trial that clears the judged cast
    page is kept even when it costs cost or clarity, but the pass share may not fall and the cast
    charge may not rise. The judged cast pages already strictly shrank above, so a judge that
    reports the same charge has nothing more to pay.
    """
    found: tuple[Candidate, PagePlan, Rank, dict[str, dict[int, str]]] | None = None
    tried = 0
    for desk in desks:
        for page, item in pins.items():
            if tried and budget.should_stop("walk", tried):
                return found
            tried += 1
            crown = {**dict(accepted.get(desk, {})), page: item}
            trial = Candidate(
                candidate.arrangements,
                {**candidate.templates, desk: CROWNED_CAST},
                crown,
                candidate.plan,
                candidate.cover,
                candidate.reasons,
            )
            paper, trial_rank = rank(
                style,
                plan,
                facts,
                cuts,
                frame,
                steps,
                compose_at,
                cost,
                judge,
                trial,
                pinned_step=step,
            )
            cleared = tuple(measure(paper, frame))
            if page in cleared or len(cleared) >= named:
                continue
            if not stated_a_crown(paper, page):
                continue
            if floor_rank is not None and (
                trial_rank[0] < floor_rank[0] or trial_rank[4] < floor_rank[4]
            ):
                continue
            if found is None or trial_rank > found[2]:
                found = (trial, paper, trial_rank, {**accepted, desk: crown})
    return found


def rank(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    compose_at: ComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
    judge: Judge | None,
    candidate: Candidate,
    *,
    pinned_step: float | None = None,
) -> tuple[PagePlan, Rank]:
    """One candidate: its paper and `(passing, -cost, *judge's finer numbers)`."""
    composed, at = best_at(
        style,
        plan,
        facts,
        cuts,
        frame,
        steps,
        candidate,
        compose_at,
        cost,
        pinned_step=pinned_step,
    )
    numbers = _numbers(judge(composed, frame)) if judge is not None else (0.0,)
    charged = -cost(composed, at, style, frame)
    return composed, (numbers[0], charged, *numbers[1:])


def best_at(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    candidate: Candidate,
    compose_at: ComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
    *,
    pinned_step: float | None = None,
) -> tuple[PagePlan, float]:
    """One candidate at the scale the style fills best (or the pinned crown scale).

    Independent steps: a `batch` callback measures them together and collects them in order.
    """
    best: tuple[float, float, PagePlan] | None = None
    picked = (pinned_step,) if pinned_step is not None else tuple(steps)
    batch = getattr(compose_at, "batch", None) if pinned_step is None else None
    if batch is not None and len(picked) > 1:
        _charges, composed, step, _charged = batch(
            style, candidate, facts, cuts, frame, picked, cost
        )
        return composed, step
    for taken, step in enumerate(picked):
        if taken and budget.should_stop("walk", taken):
            break
        composed = compose_at(style, candidate, facts, cuts, frame, step)
        charged = cost(composed, step, style, frame)
        if best is None or charged < best[0]:
            best = (charged, step, composed)
    if best is None:  # pragma: no cover - `steps` is never empty
        raise ValueError("the style names no scale to compose at")
    return best[2], best[1]
