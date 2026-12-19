"""Style-declared candidate axes: emit, deduplicate and budget one trial per choice.

One source registry serves every axis. A `plan_variant` is an editor plan, a
`cover_layout` is a drawn front, and a `treatment` is a style recipe the composer draws
inside the book. Nothing here knows a department: a new one arrives as style data.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import AxisSpec, Style

from . import flatplan_predict as score_flow
from .choices import Candidate, Variant
from .form_compose import recipe_admitted
from .furniture.covers import covers_for, floor_family, lead_family

#: The three legacy axes keep their rank slots; a new axis takes 11 or more from data.
DEFAULTS: tuple[AxisSpec, ...] = (
    AxisSpec(name="form", source="plan_variant", reader="form", slot=8),
    AxisSpec(name="lead", source="plan_variant", slot=11),
    AxisSpec(name="cover", source="cover_layout", reader="cover", slot=9),
)


def without_cover(reasons: Sequence[Reason]) -> tuple[Reason, ...]:
    return tuple(one for one in reasons if one.code != "layout.cover_admissible")


def _route_reasons(plan: EditorialPlan) -> tuple[Reason, ...]:
    route = plan.art.route
    return tuple(route.reasons) if route is not None else ()


def cover_reason(plan: EditorialPlan, facts: Mapping[str, ItemFacts], style: Style) -> Reason:
    """The default cover's admission reason, so the cover critic can read it."""
    choices = covers_for(plan, facts, lead_family(style), style)
    if choices:
        return choices[0].reason
    floor = floor_family(style)
    return Reason(
        kind="layout",
        code="layout.cover_admissible",
        params={"name": floor.family_id, "family": "cover", "match": floor.match_code},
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
        cover_reason(variant.plan, facts, style),
    )


def _budget(axis: AxisSpec, bound: int, tried: int, omitted: Sequence[str]) -> Reason:
    return Reason(
        kind="layout",
        code="layout.candidate_budget",
        params={
            "axis": axis.name,
            "bound": bound,
            "tried": tried,
            "omitted": ",".join(omitted),
        },
    )


def _specs(style: Style) -> tuple[AxisSpec, ...]:
    declared = tuple(style.judge_axes)
    named = {one.name for one in declared}
    # The flatplan adapter goes last: the three legacy axes keep their first call on the
    # shared budget, so adding a Score never starves a form, lead or cover trial.
    score_axes = tuple(one for one in declared if one.domain == "score")
    other = tuple(one for one in declared if one.domain != "score")
    defaults = tuple(one for one in DEFAULTS if one.name not in named)
    return (*other, *defaults, *score_axes)


def _source(
    axis: AxisSpec,
    *,
    variants: Sequence[Variant],
    incumbent: Candidate,
    facts: Mapping[str, ItemFacts],
    style: Style,
) -> tuple[Candidate, ...]:
    """The admissible candidates one axis declares, before dedup or budget."""
    if axis.source == "plan_variant":
        return tuple(
            replace(
                incumbent,
                plan=variant.plan,
                reasons=variant_reasons(variant, facts, style),
            )
            for variant in variants
            if variant.axis == axis.name
        )
    if axis.source == "cover_layout":
        # The editor's rank binds (D36, set 21 §3b). Only the strongest admissible cover is
        # offered, so a weaker one never replaces a stronger for a cheaper page: the chooser
        # names the cover and the fit law decides whether it prints -- inside its own family
        # (its type steps, its compact block), never by demoting the day to a lesser cover.
        return tuple(
            replace(
                incumbent,
                cover=choice.layout.name,
                reasons=(*without_cover(incumbent.reasons), choice.reason),
            )
            for choice in covers_for(incumbent.plan, facts, lead_family(style), style)[:1]
            if choice.layout.name != incumbent.cover
        )
    if axis.source == "treatment" and axis.domain == "score":
        # J5's AxisSpec keeps a closed source vocabulary. The flatplan is one treatment
        # axis whose domain names the ledger; it reads the one sequence slot and shares
        # the same candidate budget. It adds no rank and no second registry.
        spec = style.score
        if spec is None:
            return ()
        out: list[Candidate] = []
        for record in score_flow.candidates(incumbent.plan, facts, style, cap=spec.candidate_cap):
            turn = record.turns[-1] if record.turns else None
            if turn is None:
                continue
            trial = replace(
                incumbent,
                arrangements={**incumbent.arrangements, **turn.options},
                treatments={**incumbent.treatments, "score": turn.id},
            )
            out.append(
                replace(
                    trial,
                    score=record.model_copy(update={"binding": trial.identity()}),
                )
            )
        return tuple(out)
    if axis.source == "treatment":
        route = incumbent.plan.art.route
        if route is None or not any(
            form.route_id == route.route_id for form in incumbent.plan.art.forms
        ):
            return ()
        return tuple(
            replace(incumbent, treatments={axis.domain or axis.name: recipe.recipe_id})
            for recipe in style.form_recipes.values()
            if recipe.recipe_id != route.drawer and recipe_admitted(incumbent.plan, facts, recipe)
        )
    return ()


def trials(
    *,
    variants: Sequence[Variant],
    incumbent: Candidate,
    facts: Mapping[str, ItemFacts],
    style: Style,
    allowance: int,
) -> tuple[tuple[tuple[Candidate, AxisSpec], ...], tuple[Reason, ...]]:
    """One bounded trial per distinct candidate, in style order."""
    specs = _specs(style)
    groups = [
        (axis, _source(axis, variants=variants, incumbent=incumbent, facts=facts, style=style))
        for axis in specs
    ]
    active = [(axis, source) for axis, source in groups if source]
    if not active:
        return (), (
            Reason(kind="layout", code="layout.no_alternative", params={"axes": len(specs)}),
        )
    seen = {incumbent.identity()}
    chosen: list[tuple[Candidate, AxisSpec]] = []
    reported: list[Reason] = []
    remaining = max(0, allowance)
    # The legacy axes keep their pre-Score share: a score axis that joins later does not
    # divide their allowance. It spends what is left under the same cap and dedup order.
    legacy = [position for position, (axis, _) in enumerate(active) if axis.domain != "score"]
    for position, (axis, source) in enumerate(active):
        left_axes = len(legacy) - legacy.index(position) if axis.domain != "score" else 1
        bound = min(len(source), remaining // left_axes or (1 if remaining else 0))
        tried = 0
        omitted: list[str] = []
        for candidate in source:
            fingerprint = candidate.identity()
            if fingerprint in seen:
                omitted.append(candidate.name())
                continue
            if tried >= bound:
                omitted.append(candidate.name())
                continue
            seen.add(fingerprint)
            chosen.append((candidate, axis))
            tried += 1
            remaining -= 1
        if omitted:
            reported.append(_budget(axis, bound, tried, omitted))
    return tuple(chosen), tuple(reported)
