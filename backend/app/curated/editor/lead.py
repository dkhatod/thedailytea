"""Who may lead the cover, and the typed reason each candidate qualifies.

One question, one module: the lead's *rank*. `order.py` owns the reading order, the
pairings and the minutes; this module owns the candidate pool and its key. ADR-0123
decides what the key may read — importance, never a picture — and that ruling is the
reason this rule is separable enough to be read on its own.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from app.curated.contracts.common import Reason
from app.curated.contracts.eligibility import EligibilityRules
from app.curated.contracts.score import art_capacity

from .constants import FEATURES_PER_SITTING
from .modes import minutes
from .types import Placement


@dataclass(frozen=True)
class LeadChoice:
    """One placement the cover may lead with, and the typed reason it qualifies."""

    item_id: str
    reason: Reason


def eligible_leads(
    placements: Sequence[Placement], eligibility: EligibilityRules | None = None
) -> tuple[LeadChoice, ...]:
    """Every placement the lead cascade would consider, heaviest first.

    Length does not decide the lead (owner decision 4, amendment 10). When a day
    has reading features or a notice the reader marked, all of them are eligible;
    otherwise every placement is, so a day of unmarked notices opens on its
    heaviest rather than on the one that happens to carry a plate. The judge may
    choose any of these placements; the record states the item, the rule that
    admitted it, its weight and its minutes, so a lighter lead is visible rather
    than hidden by a floor. The long sitting's feature count is the one bound on
    how many choices one day emits.

    `eligibility` stays in the signature for the caller that owns the rules: no
    rule may restrict this pool, because a plate is a form, not a claim of worth
    (ADR-0123 decision 3). A refusal (`picture_ok`) belongs to the page that
    draws the plate, not to who may lead.
    """
    del eligibility
    if not placements:
        raise ValueError("an edition with no feature has no lead")
    marked = {"favourite", "continuity"}
    reading = [placement for placement in placements if placement.mode != "notice"]
    noticed = [
        placement
        for placement in placements
        if placement.mode == "notice" and any(reason.code in marked for reason in placement.reasons)
    ]
    if reading or noticed:
        pool, rule = reading + noticed, "reading_or_marked"
    else:
        pool, rule = list(placements), "heaviest_notice"
    cap = FEATURES_PER_SITTING["long"]
    # **A picture chooses the form, never the rank** — ADR-0123 decision 3, accepted by the
    # owner (D208), which names this multiplication as the defect it decided against. The
    # lead's key is the editor's weight alone; the plate's affordance is carried beside it as
    # a form fact for the art director (the alcove's treatment), never as a factor. Do not
    # multiply it back in: capacity is 1 at best and as low as 0.75, so the product can only
    # *demote* a plated story — it buried the fixture day's heaviest item for being a tall
    # honest portrait (weight 100 -> 82.2, below a weight-90 story).
    # The *pool* obeys the same rule: no plate may admit a candidate or remove one, so a day
    # of unmarked notices opens on its heaviest notice. A `pictured_notice` pool was the same
    # rank wearing a different coat; `test_a_plate_cannot_pick_the_lead_on_a_notice_only_day`
    # (test_curated_lead_rank.py) fails if it comes back. The falsifier for the key itself is
    # `test_a_tall_plate_cannot_bury_the_heaviest_story` in the same module.
    scored = [(placement, art_capacity(placement.item.picture)) for placement in pool]
    scored.sort(key=lambda one: (-one[0].weight, one[0].item.item_id))
    return tuple(
        LeadChoice(
            item_id=placement.item.item_id,
            reason=Reason(
                kind="editor",
                code="editor.lead_eligible",
                params={
                    "item": placement.item.item_id,
                    "rule": rule,
                    "weight": placement.weight,
                    "minutes": minutes(placement.item),
                    "worth": placement.weight,
                    "art_capacity": capacity,
                    "score": placement.weight * capacity,
                },
            ),
        )
        for placement, capacity in scored[:cap]
    )
