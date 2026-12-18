"""Departments as named arrangements, and the one judge that chooses a whole paper.

The walk is greedy: arrangements, then the editorial variants (form and lead), then cover
layouts, then the crown last because it reacts to the final plan. The template family is not
composed: it never beat the incumbent arrangement in the measured walk (ADR-0088 amendment 38).
`flow/candidate_walk.py` owns the bounded search bodies; this module orchestrates the axes and keeps
thin aliases for callers that learned the helpers here. Nothing draws, and the critic is never
imported: the caller hands in a judge, a cost and (for the whole-paper contour) its reason
builder.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from typing import Any, cast

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ...runtime import memo as memo_mod
from .. import axes, axes_batch, candidate_walk, compose_batch, paper_shape
from .. import budget as compose_budget
from .. import flatplan_predict as score_flow
from ..axes import variant_reasons
from ..choices import Candidate, Composed, Variant
from ..errors import FlowError
from ..page_templates import CROWNED_CAST  # noqa: F401 - re-exported for crown test callers
from ..stage_timer import OnStage, timed
from ..walk_reasons import _comparison as _comparison
from .arrange_compat import (
    ComposeAt,
    Judge,
    OldComposeAt,
    Rank,
    Score,
    SequenceReason,
    _candidate_compose,
    _crown_pins,
    _name,
    _rank,
    _search_crowned,
    _stated_a_crown,
    candidates,
    templates_for,
)
from .arrangement_offer import CHOSEN, declined_offers

__all__ = [
    "CHOSEN",
    "ComposeAt",
    "Judge",
    "OldComposeAt",
    "Rank",
    "Score",
    "SequenceReason",
    "_candidate_compose",
    "_crown_pins",
    "_name",
    "_rank",
    "_search_crowned",
    "_stated_a_crown",
    "candidates",
    "scored",
    "templates_for",
    "walked",
]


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
    memo = memo_mod.active()
    binding = memo.identity_for(candidate) if memo is not None else candidate.identity()
    return replace(candidate, score=record.model_copy(update={"binding": binding}))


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
    on_stage: OnStage | None = None,
    executor: Any | None = None,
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
    memo = memo_mod.active()

    def identity_of(chosen: Candidate) -> str:
        """One candidate's identity per request: the cost ledger, the walk, the binding."""
        return memo.identity_for(chosen) if memo is not None else chosen.identity()

    def counted_compose(
        used_style: Style, trial: Candidate, used_facts, used_cuts, used_frame, step
    ) -> PagePlan:
        nonlocal composed_calls
        composed_calls += 1
        last_identity[0] = identity_of(trial)
        return compose_at(used_style, trial, used_facts, used_cuts, used_frame, step)

    def counted_cost(paper: PagePlan, step: float, used_style: Style, used_frame: Frame) -> float:
        charged = cost(paper, step, used_style, used_frame)
        step_costs.setdefault(last_identity[0], {})[step] = charged
        return charged

    def counted_batch(
        style: Style,
        chosen: Candidate,
        facts: Mapping[str, ItemFacts],
        cuts: Mapping[str, Cut],
        frame: Frame,
        step_list: Sequence[float],
        _ignored_cost: Callable[[PagePlan, float, Style, Frame], float],
    ) -> tuple[list[tuple[float, float]], PagePlan, float, float]:
        """A scale walk's composes in one batch: the same count and cost ledger as serial.

        The batch measures with the pure `cost`; this records the charges under the
        candidate's identity, charges one call per step and returns the winning paper. A direct
        caller's compose carries no `.batch` (only `book._compose_at` builds one), so the steps
        measure here serially, in step order, with the same count and cost ledger.
        """
        nonlocal composed_calls
        raw_batch = getattr(compose_at, "batch", None)
        if raw_batch is None:
            charges, paper, step, charged = compose_batch.serial_steps(
                compose_at, style, chosen, facts, cuts, frame, step_list, cost
            )
        else:
            charges, paper, step, charged = raw_batch(
                style, chosen, facts, cuts, frame, step_list, cost
            )
        composed_calls += len(step_list)
        identity = identity_of(chosen)
        last_identity[0] = identity
        bucket = step_costs.setdefault(identity, {})
        for one, value in charges:
            bucket[one] = value
        return charges, paper, step, charged

    cast(Any, counted_compose).batch = counted_batch

    reused_steps: list[int] = []

    with timed(on_stage, "compose.arrangements"):
        best, tried = candidate_walk.arrangements(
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
    # Declined offers keep their place in the allowance's denominator (arrangement_offer).
    composed_calls += declined_offers(seed, style) * len(steps)
    composed_calls += sum(len(names) for names in templates_for(seed).values()) * len(steps)
    with timed(on_stage, "compose.crowns"):
        candidate, composed, rank = candidate_walk.crowns(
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
            reused=reused_steps.append,  # the crown reads `composed.scale_step`, not `best_at`
        )

    costs = step_costs.get(identity_of(candidate), {})
    if style.score is not None and candidate.score is None:
        candidate = scored(style, candidate, seed, facts)
    pinned = min(costs, key=lambda step: costs[step]) if costs else (steps[0] if steps else 0.0)
    budget = int((composed_calls + sum(reused_steps)) * 0.10)
    winner = 0 if base is not None else -1
    comparisons: list[Reason] = []
    with timed(on_stage, "compose.axes_trials"):
        budgeted, notes = axes.trials(
            variants=variants, incumbent=candidate, facts=facts, style=style, allowance=budget
        )
        anchor = rank

        def rank_trial(index: int) -> tuple[int, tuple[float, ...], PagePlan | None]:
            trial, axis = budgeted[index]
            paper, trial_rank = candidate_walk.rank(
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
            kept = paper if candidate_walk.accepts(anchor, trial_rank, slot=axis.slot) else None
            return index, trial_rank, kept

        precomputed = axes_batch.precompute_ranks(
            executor,
            budgeted,
            printable=lambda trial: not paper_shape.prints_alike(candidate, trial, style, facts),
            rank_trial=rank_trial,
        )
        for index, (trial, axis) in enumerate(budgeted):
            if compose_budget.should_stop("walk", len(tried)):
                break
            if paper_shape.declines_trial(candidate, trial, style, facts, tried):
                continue
            if index in precomputed and rank == anchor:
                trial_rank, paper = precomputed[index]
                composed_calls += 1
                bucket = step_costs.setdefault(identity_of(trial), {})
                bucket[pinned] = -trial_rank[1]
                if paper is None and candidate_walk.accepts(rank, trial_rank, slot=axis.slot):
                    raise FlowError("fan-out rank lost the paper of an accepted trial")
            else:
                paper, trial_rank = candidate_walk.rank(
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
            if not candidate_walk.accepts(rank, trial_rank, slot=axis.slot):
                continue
            if paper is None:  # pragma: no cover - the precomputed rank keeps the paper
                raise FlowError("the axis trial that won has no paper")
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
