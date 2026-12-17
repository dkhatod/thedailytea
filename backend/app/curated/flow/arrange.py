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
from typing import Any

from app.compose_families import OnStage
from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import PagePlan
from app.curated.contracts.style import AxisSpec, Frame, Style
from app.curated.typeset import Cut

from . import arrangement_offer, axes, search
from . import memo as memo_mod
from . import score as score_flow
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
from .arrangement_offer import arrangement_offers
from .axes import variant_reasons
from .choices import Candidate, Composed, Variant
from .errors import FlowError
from .paper_shape import prints_alike
from .stage_timer import timed
from .templates import CROWNED_CAST  # noqa: F401 - re-exported for crown test callers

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

CHOSEN = "arrangement.chosen"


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

        The batch measures every step with the pure `cost` the walk was handed (never the
        counting wrapper, whose state lives in this process), and this records the charges
        under the candidate's identity in the style's step order, charges the allowance once
        per step, and returns the winner's paper — every side effect a serial walk made.
        """
        nonlocal composed_calls
        raw_batch = getattr(compose_at, "batch", None)
        if raw_batch is not None:
            charges, paper, step, charged = raw_batch(
                style, chosen, facts, cuts, frame, step_list, cost
            )
        else:  # pragma: no cover - the drawer always carries a batch
            charges = []
            paper = None
            step, charged = step_list[0], 0.0
            for one in step_list:
                made = compose_at(style, chosen, facts, cuts, frame, one)
                value = cost(made, one, style, frame)
                charges.append((one, value))
                if paper is None or value < charged:
                    paper, step, charged = made, one, value
            paper = paper  # type: ignore[assignment]
        composed_calls += len(step_list)
        identity = identity_of(chosen)
        last_identity[0] = identity
        bucket = step_costs.setdefault(identity, {})
        for one, value in charges:
            bucket[one] = value
        return charges, paper, step, charged  # type: ignore[return-value]

    counted_compose.batch = counted_batch

    reused_steps: list[int] = []

    with timed(on_stage, "compose.arrangements"):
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
    # never shrinks the editorial axes' bound (docs/decisions.md, 14 December 2026): the
    # arrangement options beside each desk's default (amendment 39) and the template family (38).
    declined = len(arrangement_offers(seed, style)) - len(arrangement_offer.candidates(seed, style))
    composed_calls += declined * len(steps)
    composed_calls += sum(len(names) for names in templates_for(seed).values()) * len(steps)
    with timed(on_stage, "compose.crowns"):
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
        initial_rank = rank
        precomputed: dict[int, tuple[tuple[float, ...], PagePlan | None]] = {}
        width = max(1, int(getattr(executor, "width", 1)))
        if executor is not None and width > 1:
            pending = [
                index
                for index, (trial, _axis) in enumerate(budgeted)
                if not prints_alike(candidate, trial, style, facts)
            ]
            if len(pending) > 1:

                def rank_trial(index: int) -> tuple[int, tuple[float, ...], PagePlan | None]:
                    trial, axis = budgeted[index]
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
                    kept = (
                        paper
                        if search.accepts(initial_rank, trial_rank, slot=axis.slot)
                        else None
                    )
                    return index, trial_rank, kept

                chunks = [pending[i::width] for i in range(min(width, len(pending)))]
                measured = executor.map(
                    [(lambda chunk=chunk: [rank_trial(i) for i in chunk]) for chunk in chunks]
                )
                for chunk_out in measured:
                    for index, trial_rank, kept in chunk_out:
                        precomputed[index] = (trial_rank, kept)
        for index, (trial, axis) in enumerate(budgeted):
            tried.append(trial.name())
            if prints_alike(candidate, trial, style, facts):
                continue
            if index in precomputed and rank == initial_rank:
                trial_rank, paper = precomputed[index]
                composed_calls += 1
                bucket = step_costs.setdefault(identity_of(trial), {})
                bucket[pinned] = -trial_rank[1]
                if paper is None and search.accepts(rank, trial_rank, slot=axis.slot):
                    raise FlowError("fan-out rank lost the paper of an accepted trial")
            else:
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
            if not search.accepts(rank, trial_rank, slot=axis.slot):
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

