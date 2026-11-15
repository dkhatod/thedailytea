"""Assembling the editorial plan: the one document the composer reads.

The plan is a partition of the pool (contract rule: each item is a feature, a
pairing line, an upcoming notice, or a rundown row, once). Counts and the edition's
own minutes are computed here, never typed, so the cover's statement cannot
disagree with what is printed.
"""

from __future__ import annotations

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.editorial import (
    Counts,
    EditorialPlan,
    Extent,
    Feature,
    Inputs,
)
from app.curated.contracts.facts import ItemFacts

from .order import (
    by_weight,
    choose_lead,
    coming_up_items,
    pairings,
    reading_order,
    rundown,
    totals,
)
from .select import select
from .signals import preview_reason
from .types import Edition, Placement


def make_plan(edition: Edition) -> EditorialPlan:
    """One cut of one day: the features, the order, the pairings and the rundown."""
    features = select(edition)
    grouped = coming_up_items(edition.pool, features)
    lead = choose_lead(features)
    order = reading_order(features, lead)
    pairs = pairings(features, order, edition.pool, grouped)
    groups = rundown(edition.pool, features, pairs, grouped)
    sums = totals(features)
    rows = sum(len(group.item_ids) for group in groups)
    return EditorialPlan(
        schema_version=SCHEMA_VERSION,
        edition_id=edition.edition_id,
        date=edition.date,
        label=edition.label,
        inputs=Inputs(
            preset=edition.preset,
            favourites=edition.favourites,
            reader_name=edition.reader_name,
            facts_version=edition.facts_version,
        ),
        lead=lead,
        features=[_feature(placement) for placement in by_weight(features)],
        order=order,
        pairings=pairs,
        rundown=groups,
        coming_up=grouped,
        extent=Extent(read=sums["read"], watch=sums["watch"], listen=sums["listen"]),
        counts=Counts(features=len(features), rundown=rows),
    )


def _feature(placement: Placement) -> Feature:
    """One feature, with the reason a preview prints added to the selector's own."""
    reasons = list(placement.reasons)
    if placement.mode == "preview":
        reason = preview_reason(placement.item)
        if reason is not None:
            reasons.append(reason)
    return Feature(
        item_id=placement.item.item_id,
        mode=placement.mode,
        weight=placement.weight,
        reasons=reasons,
    )


def items_by_id(edition: Edition) -> dict[str, ItemFacts]:
    """The pool, keyed the way the rest of the engine names items."""
    return {item.item_id: item for item in edition.pool}
