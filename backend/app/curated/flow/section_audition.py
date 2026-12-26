"""Coverage-first audition and neutral-fit preference yielding for procedural sections.

The audition tries every authorized form at the same coverage tier before descending
the declared reverse optional-drop ladder or trimming prose paragraphs. Fit is measured
at neutral geometry so a seed draw cannot change membership; post-fit decoration is the
engine's own measured pass inside the winning envelope.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from app.curated.contracts.common import Reason
from app.curated.contracts.procedural_section import (
    FormName,
    SectionContract,
    SectionInput,
    SectionOffer,
    reason,
)

from .section_result import Resolution

_REJECT_CODES = (
    "form_rejected",
    "block_incomplete",
    "obligation_violated",
    "obligation_unresolved",
    "block_empty",
)


def active_sets(
    resolution: Resolution,
) -> list[tuple[list[SectionOffer], tuple[str, ...], list[Reason]]]:
    ordered = list(resolution.ordered)
    optional = [sid for sid in resolution.optional if any(o.id == sid for o in ordered)]
    sets: list[tuple[list[SectionOffer], tuple[str, ...], list[Reason]]] = []
    for count in range(len(optional) + 1):
        dropped_list = [optional[len(optional) - 1 - i] for i in range(count)]
        drop_set = set(dropped_list)
        active = [offer for offer in ordered if offer.id not in drop_set]
        drop_reasons = [
            reason(
                "optional_dropped",
                "layout",
                source=sid,
                cause="page_budget",
                remaining=len(ordered) - 1 - index,
            )
            for index, sid in enumerate(dropped_list)
        ]
        sets.append((active, tuple(dropped_list), drop_reasons))
    return sets


def neutral_contract(contract: SectionContract) -> SectionContract:
    if contract.layout.seed_jitter_px == 0:
        return contract
    return contract.model_copy(
        update={"layout": contract.layout.model_copy(update={"seed_jitter_px": 0})}
    )


def _preference_knob(contract: SectionContract, input_: SectionInput) -> str:
    if input_.form_preference:
        return "section.input.form_preference"
    if input_.intent.emphasis in contract.emphasis_forms:
        return f"emphasis_forms.{input_.intent.emphasis}"
    return "section.forms"


def _extend_tried(tried: list[Reason], trail: Sequence[Reason]) -> list[Reason]:
    fresh = [entry for entry in trail if entry not in tried and entry.code in _REJECT_CODES]
    tried.extend(fresh)
    return fresh


def _yield_reason(
    contract: SectionContract,
    input_: SectionInput,
    preferred: str,
    chosen: str,
    rejections: Sequence[Reason],
    active: Sequence[SectionOffer],
    resolution: Resolution,
    paragraph_limit: int | None,
) -> Reason:
    budget = next(
        (
            entry
            for entry in reversed(rejections)
            if entry.code == "form_rejected" and entry.params.get("cause") == "page_budget"
        ),
        None,
    )
    over_px = (
        max(0, int(budget.params["needed_px"]) - int(budget.params["room_px"]))
        if budget is not None
        else 0
    )
    active_optional = sum(
        1 for sid in resolution.optional if any(offer.id == sid for offer in active)
    )
    if active_optional:
        cause = "optional_coverage"
    elif paragraph_limit is not None:
        cause = "body_coverage"
    elif budget is not None:
        cause = "page_budget"
    else:
        cause = next(
            (
                entry.code
                for entry in rejections
                if entry.code
                in (
                    "obligation_violated",
                    "obligation_unresolved",
                    "block_incomplete",
                )
            ),
            "page_budget",
        )
    return reason(
        "form_preference_yielded",
        "layout",
        knob=_preference_knob(contract, input_),
        preferred=preferred,
        chosen=chosen,
        cause=cause,
        over_px=over_px,
        kept_extra=active_optional,
    )


def audition[T](
    contract: SectionContract,
    input_: SectionInput,
    resolution: Resolution,
    form_list: Sequence[FormName],
    base_reasons: Sequence[Reason],
    tried: list[Reason],
    build_attempt: Callable[..., tuple[T | None, list[Reason]]],
    *,
    trim: bool,
) -> (
    tuple[
        T,
        list[SectionOffer],
        tuple[str, ...],
        list[Reason],
        list[Reason],
        Reason | None,
    ]
    | None
):
    for active, dropped, drop_reasons in active_sets(resolution):
        limits: Sequence[int | None] = (None,)
        if trim:
            total = max(
                (
                    len([part for part in offer.facts.body if part.strip()])
                    for offer in active
                    if resolution.forms.get(offer.id) == "prose"
                ),
                default=0,
            )
            limits = tuple(range(total - 1, 0, -1))
        for limit in limits:
            preferred_failed = False
            preferred_rejections: list[Reason] = []
            for index, form in enumerate(form_list):
                prior = [*base_reasons, *tried]
                attempt, trail = build_attempt(
                    form,
                    active,
                    paragraph_limit=limit,
                    dropped=dropped,
                    drop_reasons=drop_reasons,
                    prior=prior,
                )
                if attempt is not None:
                    yield_reason = None
                    if index > 0 and preferred_failed:
                        yield_reason = _yield_reason(
                            contract,
                            input_,
                            form_list[0],
                            form,
                            preferred_rejections,
                            active,
                            resolution,
                            limit,
                        )
                    return attempt, active, dropped, drop_reasons, prior, yield_reason
                fresh = _extend_tried(tried, trail)
                if index == 0:
                    preferred_failed = True
                    preferred_rejections = fresh
    return None


__all__ = ["active_sets", "audition", "neutral_contract"]
