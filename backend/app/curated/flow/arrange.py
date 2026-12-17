"""Departments as named arrangements, and the one judge that chooses a whole paper.

The walk is greedy: arrangements, then the editorial variants (form and lead), then cover
layouts, then the crown last because it reacts to the final plan. The template family is not
composed: it never beat the incumbent arrangement in the measured walk (ADR-0088 amendment 38).
`flow/search.py` owns the bounded search bodies; this module orchestrates the axes and keeps
thin aliases for callers that learned the helpers here. Nothing draws, and the critic is never
imported: the caller hands in a judge, a cost and (for the whole-paper contour) its reason
builder.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import AxisSpec, Frame, Style
from app.curated.typeset import Cut

from . import axes, search
from . import score as score_flow
from .axes import variant_reasons
from .choices import Candidate, Composed, Variant
from .templates import CROWNED_CAST  # noqa: F401 - re-exported for crown test callers

Score = search.Score
Rank = search.Rank
Judge = search.Judge
ComposeAt = search.ComposeAt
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


def candidates(plan: EditorialPlan, style: Style) -> list[dict[str, str]]:
    return search.candidates(plan, style)


def templates_for(plan: EditorialPlan) -> dict[str, tuple[str, ...]]:
    return search.templates_for(plan)


def _candidate_compose(compose_at: OldComposeAt) -> ComposeAt:
    """Adapt the old explicit-axis callback to the candidate callback the walk uses."""

    def composed(style: Style, candidate: Candidate, facts, cuts, frame, step) -> PagePlan:
        return compose_at(
            style,
            candidate.plan,
            facts,
            cuts,
            frame,
            step,
            candidate.arrangements,
            candidate.templates,
            candidate.crowns,
        )

    return composed


def scored(
    style: Style, candidate: Candidate, seed: EditorialPlan, facts: Mapping[str, ItemFacts]
) -> Candidate:
    """The flatplan record a paper carries, bound to the paper it is drawn from.

    A settled plan is a different paper (its figures moved), so its record is predicted again and
    re-bound: a settling pass that kept the first pass's binding would print a record for a paper
    the reader does not hold.
    """
    if style.score is None:
        return candidate
    record = score_flow.predict(seed, facts, style)
    return replace(candidate, score=record.model_copy(update={"binding": candidate.identity()}))


def walked(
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
) -> Composed:
    """Compose, keeping the choice it made and the reasons it printed.

    The ledger settles by composing the *same* paper again with the figures it printed, so the
    caller needs the candidate and its step, not only the pages: a second search would decide
    the same paper a second time.
    """
    base = variants[0] if variants else None
    seed = base.plan if base is not None else plan
    reasons = variant_reasons(base, facts, style) if base is not None else ()

    # One counter for the whole incumbent walk: the allowance is ten per cent of the
    # compositions that would have happened without the new axes, not a fixed slot count.
    composed_calls = 0
    last_identity = [""]
    step_costs: dict[str, dict[float, float]] = {}

    def counted_compose(
        used_style: Style, trial: Candidate, used_facts, used_cuts, used_frame, step
    ) -> PagePlan:
        nonlocal composed_calls
        composed_calls += 1
        last_identity[0] = trial.identity()
        return compose_at(used_style, trial, used_facts, used_cuts, used_frame, step)

    def counted_cost(paper: PagePlan, step: float, used_style: Style, used_frame: Frame) -> float:
        charged = cost(paper, step, used_style, used_frame)
        step_costs.setdefault(last_identity[0], {})[step] = charged
        return charged

    def counted_reused(count: int) -> None:
        """A walk the axes declined still counts: the allowance is not inferred from work done."""
        nonlocal composed_calls
        composed_calls += count

    best, tried = search.arrangements(
        style,
        seed,
        facts,
        cuts,
        frame,
        steps,
        counted_compose,
        counted_cost,
        judge,
        reasons=reasons,
    )
    candidate, composed, rank = best
    # The offers the walk declines still count in the allowance's denominator, so a cheaper walk
    # does not shrink the editorial axes' bound (docs/decisions.md, 14 December 2026): the
    # arrangement options beside the default (`search.arrangement_offers`) and the template
    # family. The template family is not composed: the study curated-prune-2026-12-16 measured
    # 0 wins in 16 candidates per issue over five warm issues (80 composes = 45-48 % of compose),
    # every template compose printing the incumbent arrangement paper byte-for-byte
    # (ADR-0088 amendment 38). The arrangement options are not composed either: the composer
    # never reads the arrangement map, so every option prints the default's paper and ties its
    # rank (0 wins in 12 warm candidates, 50/50 identical papers; ADR-0088 amendment 39).
    composed_calls += (len(search.arrangement_offers(seed, style)) - 1) * len(steps)
    composed_calls += sum(len(names) for names in templates_for(seed).values()) * len(steps)
    candidate, composed, rank = search.crowns(
        style,
        seed,
        facts,
        cuts,
        frame,
        steps,
        counted_compose,
        counted_cost,
        judge,
        incumbent=(candidate, composed, rank),
        template_desks=tuple(templates_for(seed)),
        # The incumbent paper states the step it was composed at, so crowns composes none of the
        # scale walk again (measured: 20/20 exact `(frame, candidate, step)` duplicates over five
        # warm issues, 439 ms/issue). Its declined composes still count below.
        reused=counted_reused,
    )

    costs = step_costs.get(candidate.identity(), {})
    if style.score is not None and candidate.score is None:
        candidate = scored(style, candidate, seed, facts)
    pinned = min(costs, key=lambda step: costs[step]) if costs else (steps[0] if steps else 0.0)
    budget = int(composed_calls * 0.10)
    budgeted, notes = axes.trials(
        variants=variants, incumbent=candidate, facts=facts, style=style, allowance=budget
    )

    winner = 0 if base is not None else -1
    comparisons: list[Reason] = []
    for trial, axis in budgeted:
        paper, trial_rank = search.rank(
            style,
            seed,
            facts,
            cuts,
            frame,
            steps,
            counted_compose,
            counted_cost,
            judge,
            trial,
            pinned_step=pinned,
        )
        tried.append(trial.name())
        if not search.accepts(rank, trial_rank, slot=axis.slot):
            continue
        comparisons.append(_comparison(candidate, trial, rank, trial_rank, axis))
        candidate, composed, rank = trial, paper, trial_rank
        if axis.source == "plan_variant":
            winner = next(
                (index for index, one in enumerate(variants) if one.plan == trial.plan), winner
            )

    findings = [*composed.findings, *comparisons, *notes]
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
    trace = tuple(findings[len(composed.findings) :])
    paper = composed.model_copy(update={"findings": findings, "score": candidate.score})
    return Composed(paper=paper, candidate=candidate, step=paper.scale_step, trace=trace)


def _comparison(
    incumbent: Candidate, trial: Candidate, before: Rank, after: Rank, axis: AxisSpec
) -> Reason:
    """A new-axis win as a structured reason: names, key and numbers, never prose."""
    slot = axis.slot
    return Reason(
        kind="layout",
        code="layout.judge_comparison",
        params={
            "winner": trial.name(),
            "runner_up": incumbent.name(),
            "key": axis.name,
            "winner_value": round(after[slot], 4) if len(after) > slot else 0.0,
            "runner_value": round(before[slot], 4) if len(before) > slot else 0.0,
            **search.diagnostics(before, after),
        },
    )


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
        first if isinstance(first, Candidate) else Candidate(dict(arrangements), {}, {}, plan)
    )
    chosen, paper, rank = search.crowns(
        style,
        plan,
        facts,
        cuts,
        frame,
        steps,
        _candidate_compose(compose_at),
        cost,
        judge,
        incumbent=(candidate, paper, rank),
        template_desks=tuple(templates_for(plan)),
    )
    return dict(chosen.templates), paper, rank


def _stated_a_crown(paper: PagePlan, page: int) -> bool:
    return search.stated_a_crown(paper, page)


def _crown_pins(paper: PagePlan, pages: Sequence[int]) -> dict[int, str]:
    return search.crown_pins(paper, pages)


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
        style,
        plan,
        facts,
        cuts,
        frame,
        steps,
        _candidate_compose(compose_at),
        cost,
        judge,
        candidate,
        pinned_step=pinned_step,
    )


def _name(arrangements: Mapping[str, str], templates: Mapping[str, str]) -> str:
    parts = [f"{desk}:{name}" for desk, name in arrangements.items() if name]
    parts += [f"{desk}@{name}" for desk, name in templates.items() if name]
    return "+".join(parts)
