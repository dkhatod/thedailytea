"""Departments as named arrangements, and the one judge that chooses a whole paper.

The walk is greedy: arrangements, templates, then the editorial variants (form and lead),
then cover layouts, then the crown last because it reacts to the final plan. `flow/search.py`
owns the bounded search bodies; this module orchestrates the axes and keeps thin aliases for
callers that learned the helpers here. Nothing draws, and the critic is never imported: the
caller hands in a judge, a cost and (for the whole-paper contour) its reason builder.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from . import search
from .choices import Candidate, Variant
from .furniture.covers import covers_for, lead_family
from .templates import CROWNED_CAST  # noqa: F401 - re-exported for crown test callers

Score = search.Score
Rank = search.Rank
Judge = search.Judge
ComposeAt = search.ComposeAt
DEFAULTS = search.DEFAULTS
OPTIONS = search.OPTIONS
ORDER = search.ORDER
CHOSEN = "arrangement.chosen"

#: The old callback shape, kept for tests and callers that pass arrangements explicitly.
OldComposeAt = Callable[
    [
        Style,
        EditorialPlan,
        Mapping[str, ItemFacts],
        Mapping[str, Cut],
        Frame,
        float,
        Mapping[str, str],
        Mapping[str, str],
        Mapping[int, str] | None,
    ],
    PagePlan,
]
SequenceReason = Callable[[PagePlan], Reason]


def candidates(plan: EditorialPlan) -> list[dict[str, str]]:
    return search.candidates(plan)


def templates_for(plan: EditorialPlan) -> dict[str, tuple[str, ...]]:
    return search.templates_for(plan)


def _candidate_compose(compose_at: OldComposeAt) -> ComposeAt:
    """Adapt the old explicit-axis callback to the candidate callback the walk uses."""

    def composed(style: Style, candidate: Candidate, facts, cuts, frame, step) -> PagePlan:
        return compose_at(
            style, candidate.plan, facts, cuts, frame, step,
            candidate.arrangements, candidate.templates, candidate.crowns,
        )

    return composed


def _route_reasons(plan: EditorialPlan) -> tuple[Reason, ...]:
    route = plan.art.route
    return tuple(route.reasons) if route is not None else ()


def _cover_reason(plan: EditorialPlan, facts: Mapping[str, ItemFacts], style: Style) -> Reason:
    """The default cover's admission reason, so the cover critic can read it."""
    choices = covers_for(plan, facts, lead_family(style))
    if choices:
        return choices[0].reason
    return Reason(
        kind="layout",
        code="layout.cover_admissible",
        params={"name": "type-only", "family": "cover", "match": "type_only"},
    )


def variant_reasons(
    variant: Variant, facts: Mapping[str, ItemFacts], style: Style
) -> tuple[Reason, ...]:
    """Every emission on a winning paper, copied to `PagePlan.findings` before judging."""
    distinct = () if variant.reason == variant.lead_reason else (variant.reason,)
    return (
        *distinct,
        variant.lead_reason,
        *_route_reasons(variant.plan),
        _cover_reason(variant.plan, facts, style),
    )


def _without_cover(reasons: tuple[Reason, ...]) -> tuple[Reason, ...]:
    return tuple(one for one in reasons if one.code != "layout.cover_admissible")


def choose(
    *,
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    compose_at: ComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
    judge: Judge | None = None,
    variants: tuple[Variant, ...] = (),
    sequence_reason: SequenceReason | None = None,
) -> PagePlan:
    """Compose the candidates that fit and keep the one the judge prefers.

    The first three axes keep their strict rank order. A new axis wins only under D3: no
    first-tier key worsens, its own key strictly improves and the edition's cost stays within
    +10%. `layout.judge_comparison` names the runner-up and the deciding key.
    """
    base = variants[0] if variants else None
    seed = base.plan if base is not None else plan
    reasons = variant_reasons(base, facts, style) if base is not None else ()
    best, tried = search.arrangements(
        style, seed, facts, cuts, frame, steps, compose_at, cost, judge, reasons=reasons
    )
    candidate, composed, rank = best
    candidate, composed, rank = search.templates(
        style, seed, facts, cuts, frame, steps, compose_at, cost, judge,
        incumbent=(candidate, composed, rank),
    )
    candidate, composed, rank = search.crowns(
        style, seed, facts, cuts, frame, steps, compose_at, cost, judge,
        incumbent=(candidate, composed, rank),
        template_desks=tuple(templates_for(seed)),
    )

    winner = 0 if base is not None else -1
    comparisons: list[Reason] = []
    route_kept: str | None = None
    lead_kept: str | None = None
    for index, variant in enumerate(variants[1:], start=1):
        if variant.axis not in {"form", "lead"}:
            continue
        route_id = variant.plan.art.route.route_id if variant.plan.art.route else None
        if route_kept is not None and route_id != route_kept:
            continue
        if lead_kept is not None and variant.plan.lead != lead_kept:
            continue
        trial = replace(
            candidate, plan=variant.plan, reasons=variant_reasons(variant, facts, style)
        )
        paper, trial_rank = search.rank(
            style, seed, facts, cuts, frame, steps, compose_at, cost, judge, trial
        )
        tried.append(trial.name())
        own_key = 8 if variant.axis == "form" else 9
        if not search.accepts(rank, trial_rank, own_key=own_key):
            continue
        comparisons.append(_comparison(candidate, trial, rank, trial_rank, own_key))
        candidate, composed, rank = trial, paper, trial_rank
        winner = index
        if variant.axis == "form":
            route_kept = route_id
        else:
            lead_kept = variant.plan.lead

    for choice in covers_for(candidate.plan, facts, lead_family(style)):
        if choice.layout.name == candidate.cover:
            continue
        trial = replace(
            candidate,
            cover=choice.layout.name,
            reasons=(*_without_cover(candidate.reasons), choice.reason),
        )
        paper, trial_rank = search.rank(
            style, seed, facts, cuts, frame, steps, compose_at, cost, judge, trial
        )
        tried.append(trial.name())
        if not search.accepts(rank, trial_rank, own_key=9):
            continue
        comparisons.append(_comparison(candidate, trial, rank, trial_rank, 9))
        candidate, composed, rank = trial, paper, trial_rank

    findings = [*composed.findings, *comparisons]
    if sequence_reason is not None:
        findings.append(sequence_reason(composed))
    findings.append(
        Reason(
            kind="layout",
            code=CHOSEN,
            params={
                "name": candidate.name(),
                "score": round(rank[0], 4),
                "entries": round(rank[2], 4) if len(rank) > 2 else round(rank[0], 4),
                "clarity": round(rank[3], 4) if len(rank) > 3 else round(rank[0], 4),
                "cast": round(-rank[4], 4) if len(rank) > 4 else 0.0,
                "holes": round(-rank[5], 4) if len(rank) > 5 else 0.0,
                "zigzags": round(-rank[6], 4) if len(rank) > 6 else 0.0,
                "counter": round(-rank[7], 4) if len(rank) > 7 else 0.0,
                "variant": winner,
                "tried": ",".join(tried),
            },
        )
    )
    return composed.model_copy(update={"findings": findings})


def _comparison(
    incumbent: Candidate, trial: Candidate, before: Rank, after: Rank, key: int
) -> Reason:
    """A new-axis win as a structured reason: names, key and numbers, never prose."""
    return Reason(
        kind="layout",
        code="layout.judge_comparison",
        params={
            "winner": trial.name(),
            "runner_up": incumbent.name(),
            "key": "form" if key == 8 else "cover",
            "winner_value": round(after[key], 4) if len(after) > key else 0.0,
            "runner_value": round(before[key], 4) if len(before) > key else 0.0,
            **search.diagnostics(before, after),
        },
    )


def _search_arrangements(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    compose_at: OldComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
    judge: Judge | None,
    *,
    reasons: tuple[Reason, ...] = (),
) -> tuple[tuple[Mapping[str, str], PagePlan, Rank], list[str]]:
    """Compatibility wrapper: the old callback shape, the new candidate walk."""
    callback = _candidate_compose(compose_at)
    (candidate, paper, rank), tried = search.arrangements(
        style, plan, facts, cuts, frame, steps, callback, cost, judge, reasons=reasons
    )
    return (candidate.arrangements, paper, rank), tried


def _search_templates(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    compose_at: OldComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
    judge: Judge | None,
    *,
    arrangements: Mapping[str, str],
    incumbent: tuple[Candidate | PagePlan, PagePlan, Rank] | tuple[PagePlan, Rank],
) -> tuple[dict[str, str], PagePlan, Rank]:
    """Compatibility wrapper: old callers keep their two- or three-part incumbent."""
    if len(incumbent) == 2:
        paper, rank = incumbent
        candidate = Candidate(dict(arrangements), {}, {}, plan)
    else:
        first, paper, rank = incumbent
        candidate = (
            first if isinstance(first, Candidate) else Candidate(dict(arrangements), {}, {}, plan)
        )
    chosen, paper, rank = search.templates(
        style, plan, facts, cuts, frame, steps, _candidate_compose(compose_at), cost, judge,
        incumbent=(candidate, paper, rank),
    )
    return dict(chosen.templates), paper, rank


def _search_crowned(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    compose_at: OldComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
    judge: Judge | None,
    *,
    arrangements: Mapping[str, str],
    incumbent: (
        tuple[Candidate | Mapping[str, str], PagePlan, Rank]
        | tuple[Mapping[str, str], PagePlan, Rank]
    ),
) -> tuple[dict[str, str], PagePlan, Rank]:
    """Compatibility wrapper: crowns keep the old incumbent shape for old callers."""
    first, paper, rank = incumbent
    candidate = (
        first
        if isinstance(first, Candidate)
        else Candidate(dict(arrangements), {}, {}, plan)
    )
    chosen, paper, rank = search.crowns(
        style, plan, facts, cuts, frame, steps, _candidate_compose(compose_at), cost, judge,
        incumbent=(candidate, paper, rank),
        template_desks=tuple(templates_for(plan)),
    )
    return dict(chosen.templates), paper, rank


def _crown_one_page(*args, **kwargs):
    """Compatibility alias: the body lives in `flow.search`."""
    return search.crown_one_page(*args, **kwargs)


def _stated_a_crown(paper: PagePlan, page: int) -> bool:
    return search.stated_a_crown(paper, page)


def _crown_pins(paper: PagePlan, pages: Sequence[int]) -> dict[int, str]:
    return search.crown_pins(paper, pages)


def _cast_desks(paper: PagePlan, pins: Mapping[int, str]) -> list[str]:
    return search.cast_desks(paper, pins)


def _rank(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    steps: Sequence[float],
    compose_at: OldComposeAt,
    cost: Callable[[PagePlan, float, Style, Frame], float],
    judge: Judge | None,
    arrangements: Mapping[str, str],
    templates: Mapping[str, str],
    crowns: Mapping[int, str] | None = None,
    *,
    pinned_step: float | None = None,
) -> tuple[PagePlan, Rank]:
    """Compatibility wrapper: one candidate, old explicit-axis signature."""
    candidate = Candidate(dict(arrangements), dict(templates), dict(crowns or {}), plan)
    return search.rank(
        style, plan, facts, cuts, frame, steps, _candidate_compose(compose_at), cost, judge,
        candidate, pinned_step=pinned_step,
    )


def _name(arrangements: Mapping[str, str], templates: Mapping[str, str]) -> str:
    parts = [f"{desk}:{name}" for desk, name in arrangements.items() if name]
    parts += [f"{desk}@{name}" for desk, name in templates.items() if name]
    return "+".join(parts)


def _best_at(*args, **kwargs) -> tuple[PagePlan, float]:
    """Compatibility alias for the explicit-axis helper used by older callers."""
    return search.best_at(*args, **kwargs)
