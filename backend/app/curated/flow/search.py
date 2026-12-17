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

from .choices import Candidate
from .deskflow import TEMPLATE_ORDER
from .templates import CROWNED_CAST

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


def arrangement_offers(plan: EditorialPlan, style: Style) -> list[dict[str, str]]:
    """Every arrangement map the style declares for the printed desks, the default first.

    No desk name is known here. A new section adds one `score.desk_options` row and joins with
    no Python branch; a style without a Score keeps its old empty arrangement.

    The walk composes the first map only (`candidates`): `section_types.Built.arrangements` has
    no reader, so a desk's other `score.desk_options` names print the same paper and tie the
    same rank (study curated-prune-2026-12-16 re-run on the templates-pruned tree: the news
    desk's `brief_columns` option won 0 of 12 warm candidates, 25/25 composes printed the
    default's paper, 10/10 rank tuples were equal). They stay declared offers and count in the
    allowance's denominator (`arrange.walked`).
    """
    options = style.score.desk_options if style.score is not None else {}
    defaults = {desk: names[0] for desk, names in options.items() if names}
    maps: list[dict[str, str]] = [dict(defaults)]
    printed = {desk.desk_id for desk in plan.desks if desk.item_ids}
    for desk in plan.desks:
        if desk.desk_id not in printed:
            continue
        for option in options.get(desk.desk_id, ())[1:]:
            if option != defaults.get(desk.desk_id):
                maps.append({**defaults, desk.desk_id: option})
    return maps


def candidates(plan: EditorialPlan, style: Style) -> list[dict[str, str]]:
    """The one arrangement map the walk composes: each printed desk's declared default.

    `arrangement_offers` names the options the style declares beside it.
    """
    return arrangement_offers(plan, style)[:1]


def templates_for(plan: EditorialPlan) -> dict[str, tuple[str, ...]]:
    """The page templates each printed, non-feature department may try."""
    return {
        desk.desk_id: TEMPLATE_ORDER[desk.format]
        for desk in plan.desks
        if desk.item_ids and desk.format in TEMPLATE_ORDER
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
) -> tuple[Candidate, PagePlan, Rank]:
    """The templates that beat the first fit, one department at a time."""
    candidate, composed, candidate_rank = incumbent
    chosen: Mapping[str, str] = {}
    for desk, names in templates_for(plan).items():
        for name in names:
            if name == chosen.get(desk):
                continue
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
) -> tuple[Candidate, PagePlan, Rank, dict[str, dict[int, str]]] | None:
    """The best-ranked crown that clears its judged page and strictly shrinks the floor."""
    found: tuple[Candidate, PagePlan, Rank, dict[str, dict[int, str]]] | None = None
    for desk in desks:
        for page, item in pins.items():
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
            if found is None or trial_rank > found[2]:
                found = (trial, paper, trial_rank, {**accepted, desk: crown})
    return found


def stated_a_crown(paper: PagePlan, page: int) -> bool:
    """Whether the trial's paper actually states a crown on the page it was asked to crown."""
    return any(
        one.code == "layout.desk_crowned" and one.params.get("page") == page
        for one in paper.findings
    )


def crown_pins(paper: PagePlan, pages: Sequence[int]) -> dict[int, str]:
    """The first item each judged cast page prints, as the crown's own lead."""
    wanted = set(pages)
    pins: dict[int, str] = {}
    for page in paper.pages:
        if page.n not in wanted:
            continue
        for primitive in page.primitives:
            item_id = primitive.item_id or primitive.picture_item_id
            if item_id is not None:
                pins[page.n] = item_id
                break
    return pins


def cast_desks(paper: PagePlan, pins: Mapping[int, str]) -> list[str]:
    """The departments that print the judged cast pages, in page order, once each."""
    found: dict[str, int] = {}
    for page in paper.pages:
        if page.n not in pins:
            continue
        for primitive in page.primitives:
            group = primitive.group_id or ""
            if not group.startswith(("rundown:desk:", "page:desk:")):
                continue
            found.setdefault(group.split(":", 3)[2], page.n)
            break
    return [desk for desk, _ in sorted(found.items(), key=lambda one: one[1])]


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
    """One candidate at the scale the style fills best (or the pinned crown scale)."""
    best: tuple[float, float, PagePlan] | None = None
    for step in (pinned_step,) if pinned_step is not None else steps:
        composed = compose_at(style, candidate, facts, cuts, frame, step)
        charged = cost(composed, step, style, frame)
        if best is None or charged < best[0]:
            best = (charged, step, composed)
    if best is None:  # pragma: no cover - `steps` is never empty
        raise ValueError("the style names no scale to compose at")
    return best[2], best[1]
