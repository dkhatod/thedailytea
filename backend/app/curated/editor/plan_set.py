"""The incumbent and one whole plan per admissible form and lead, in the editor's order.

Split out of `editor/edition_plan.py` (which sat at its recorded budget) so the alternate batch and
its order stay one small module; `plan.py` imports `make_plan_set` back.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping

from app.curated.contracts.body_cut import CutRule
from app.curated.contracts.style import Style
from app.curated.runtime.fanout import Executor

from .direction import printed_items
from .edition_plan import (
    PlanSet,
    PlanVariant,
    _lead_reason,
    _placements,
    items_by_id,
    make_plan,
)
from .lead import eligible_leads
from .route import select_routes
from .types import Edition


def make_plan_set(
    edition: Edition,
    *,
    cut_rule: CutRule,
    words_per_minute: int = 238,
    cadence: Mapping[str, int] | None = None,
    no_fit_ids: Collection[str] = (),
    style: Style | None = None,
    executor: Executor | None = None,
) -> PlanSet:
    """Build the incumbent and one whole plan per admissible form and lead.

    Every alternate is rebuilt through `make_plan`, so the reading order, pairings,
    rundown and ledger agree with the lead and route it prints. Cover layouts are
    emitted by the flow's cover chooser, not here: they change the drawing, not the
    editorial plan. With one admissible form and one lead this emits one plan.
    """
    base = make_plan(
        edition,
        cut_rule=cut_rule,
        words_per_minute=words_per_minute,
        cadence=cadence,
        no_fit_ids=no_fit_ids,
        style=style,
    )
    facts = items_by_id(edition)
    lead_reason = _lead_reason(base, facts)
    variants = [PlanVariant(base, "incumbent", lead_reason, lead_reason)]
    placements = _placements(base, facts)
    # The alternate for a lead hands the editor the placement the day emitted, not an id: a
    # placement a desk gave room to may not be in the whole day's selection, and its own cut
    # and reasons are what the judge chose (`editor/desk_plan.py`).
    emitted = {placement.item.item_id: placement for placement in placements}
    lead_choices = list(eligible_leads(placements)[1:]) if placements else []
    decisions = []
    if style is not None and base.lead is not None:
        items, entries = printed_items(base, facts)
        decisions = list(
            select_routes(
                items,
                entries,
                style=style,
                desk_ids=style.desk_ids() if style else (),
                desks={desk.desk_id for desk in base.desks if desk.item_ids},
            )[1:]
        )
    # Every alternate is one whole `make_plan` over the same edition and the same base, so
    # the alternates are independent: measure them in one batch over the fan-out (the parent
    # already holds the edition), and append them in the editor's own order below.
    tasks = [
        (
            lambda choice=choice: make_plan(
                edition,
                cut_rule=cut_rule,
                words_per_minute=words_per_minute,
                cadence=cadence,
                no_fit_ids=no_fit_ids,
                style=style,
                lead_override=emitted[choice.item_id],
            )
        )
        for choice in lead_choices
    ]
    tasks += [
        (
            lambda decision=decision: make_plan(
                edition,
                cut_rule=cut_rule,
                words_per_minute=words_per_minute,
                cadence=cadence,
                no_fit_ids=no_fit_ids,
                style=style,
                route_override=decision,
            )
        )
        for decision in decisions
    ]
    if len(tasks) > 1 and executor is not None:
        alternates = executor.map(tasks)
    else:
        alternates = [task() for task in tasks]
    for index, choice in enumerate(lead_choices):
        variants.append(PlanVariant(alternates[index], "lead", choice.reason, choice.reason))
    offset = len(lead_choices)
    for index, decision in enumerate(decisions):
        alternate = alternates[offset + index]
        variants.append(
            PlanVariant(
                alternate,
                "form",
                decision.selection.reasons[0],
                _lead_reason(alternate, facts),
            )
        )
    return PlanSet(tuple(variants))
