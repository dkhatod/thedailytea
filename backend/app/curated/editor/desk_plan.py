"""Desk-aware selection and assembly, separate from the legacy editor path."""

from collections import defaultdict
from dataclasses import replace
from typing import Literal

from app.curated.contracts.common import SCHEMA_VERSION, Reason
from app.curated.contracts.editorial import Counts, DeskPlan, EditorialPlan, Extent, RundownMore

from .constants import RUNDOWN_ROWS, SITTING_MINUTES
from .desks import DESK_IDS, desk_for
from .modes import read_cost
from .order import (
    by_weight,
    capped_rows,
    choose_lead,
    coming_up_items,
    pairings,
    reading_order,
    row_reasons,
    rundown,
    totals,
)
from .select import notice_cap, select
from .types import EditError, Edition, Placement

DESK_META: dict[
    str, tuple[str, Literal["feature", "briefing", "agenda", "watch_grid", "digest"]]
] = {
    "news": ("News", "briefing"),
    "local": ("Local", "agenda"),
    "watching": ("Watching", "watch_grid"),
    "listening": ("Listening", "digest"),
    "long_reads": ("Long reads", "feature"),
    "more": ("More", "digest"),
}
READING_DESKS = ("news", "long_reads")


def _select_desks(
    edition: Edition, membership: dict[str, str]
) -> tuple[list[Placement], dict[str, int], str | None]:
    """Lead first, then each desk's share, then return unused minutes to the pool."""
    sitting = SITTING_MINUTES[edition.preset.time]
    desk_cap = sitting * 3 // 5
    # Select the lead against the whole sitting: the desk cap must not evict it.
    all_features = select(edition)
    if not all_features:
        return [], dict.fromkeys(DESK_IDS, 0), None
    lead_id = choose_lead(all_features)
    lead = next(p for p in all_features if p.item.item_id == lead_id)
    lead_desk = membership[lead_id]
    chosen = [lead]
    spent = dict.fromkeys(DESK_IDS, 0)
    spent[lead_desk] = read_cost(lead.item, lead.mode)
    shares = dict.fromkeys(READING_DESKS, sitting // 2)
    shares[READING_DESKS[0]] += sitting % 2
    for desk in DESK_IDS:
        budget = min(
            max(0, sitting - sum(spent.values())),
            max(0, min(shares.get(desk, 0), desk_cap) - spent[desk]),
        )
        candidates = [
            i for i in edition.pool if membership[i.item_id] == desk and i.item_id != lead_id
        ]
        selected = select(replace(edition, pool=candidates), budget=budget)
        chosen.extend(selected)
        spent[desk] += sum(read_cost(p.item, p.mode) for p in selected)
    remaining = sitting - sum(spent.values())
    # Offer the pool to each desk's next best candidate, one at a time.
    while remaining > 0:
        used = {p.item.item_id for p in chosen}
        offers: list[tuple[str, Placement]] = []
        for desk in READING_DESKS:
            budget = min(remaining, max(0, desk_cap - spent[desk]))
            if not budget:
                continue
            pool = [
                i for i in edition.pool if membership[i.item_id] == desk and i.item_id not in used
            ]
            options = select(replace(edition, pool=pool), budget=budget)
            if options and (
                options[0].mode != "notice"
                or sum(p.mode == "notice" for p in chosen) < notice_cap(edition)
            ):
                offers.append((desk, options[0]))
        if not offers:
            break
        desk, placement = max(offers, key=lambda offer: (offer[1].weight, offer[1].item.item_id))
        cost = read_cost(placement.item, placement.mode)
        chosen.append(placement)
        spent[desk] += cost
        remaining -= cost
    return chosen, spent, lead_id


def make_desk_plan(edition: Edition) -> EditorialPlan:
    """Build the global partition and its stable desk ownership."""
    from .plan import _feature, _inputs

    if edition.source_desks is None:
        raise ValueError("desk plans require an explicit source mapping")
    if not edition.pool:
        # The same refusal as the legacy path's empty rundown: nothing to print, no edition.
        raise EditError("no item in this pool can be printed: there is no edition to make")
    matches = {item.item_id: desk_for(item, edition.source_desks) for item in edition.pool}
    membership = {item_id: match[0] for item_id, match in matches.items()}
    features, spent, lead = _select_desks(edition, membership)
    coming = coming_up_items(edition.pool, features, edition)
    order = reading_order(features, lead) if lead else []
    pairs = []
    for desk in DESK_IDS:
        desk_pool = [item for item in edition.pool if membership[item.item_id] == desk]
        desk_features = [p for p in features if membership[p.item.item_id] == desk]
        desk_order = [item_id for item_id in order if membership[item_id] == desk]
        pairs.extend(pairings(desk_features, desk_order, desk_pool, coming, edition))
    full = rundown(edition.pool, features, pairs, coming)
    groups, raw_more = capped_rows(full, edition.pool, edition, cap=RUNDOWN_ROWS)
    by_id = {item.item_id: item for item in edition.pool}
    remainder: dict[tuple[str, str], list[str]] = defaultdict(list)
    for entry in raw_more:
        for item_id in entry.item_ids:
            remainder[(membership[item_id], entry.source_id)].append(item_id)
    more = [
        RundownMore(
            desk_id=desk,
            source_id=source,
            source_name=by_id[ids[0]].outlet or by_id[ids[0]].creator.name,
            count=len(ids),
            item_ids=ids,
        )
        for (desk, source), ids in remainder.items()
    ]
    more.extend(
        RundownMore(source_id=source, source_name=name, count=count, capped_count=count)
        for source, (name, count) in edition.capped_sources.items()
        if count > 0
    )
    row_ids = [item_id for group in groups for item_id in group.item_ids]
    paired_ids = [item_id for pair in pairs for item_id in pair.item_ids]
    owned = set(row_ids + paired_ids + coming + [p.item.item_id for p in features])
    sitting = SITTING_MINUTES[edition.preset.time]
    desks = []
    for desk in DESK_IDS:
        items = [
            item.item_id
            for item in edition.pool
            if item.item_id in owned and membership[item.item_id] == desk
        ]
        empty = None if items else ("no_room" if desk in membership.values() else "no_new_items")
        usual = (sitting + (1 if desk == "news" else 0)) // 2 if desk in READING_DESKS else 0
        reasons = [
            Reason(
                kind="room",
                code="usual",
                params={"factor": 1, "usual": usual, "given": spent[desk]},
            )
        ]
        if lead in items:
            reasons.append(Reason(kind="room", code="lead"))
        if spent[desk] > usual:
            reasons.append(
                Reason(kind="room", code="pooled", params={"minutes": spent[desk] - usual})
            )
        if empty:
            reasons.append(Reason(kind="desk", code=empty))
        name, fmt = DESK_META[desk]
        desks.append(
            DeskPlan(
                desk_id=desk,
                name=name,
                format=fmt,
                item_ids=items,
                lead=lead if lead in items else None,
                features=[p.item.item_id for p in features if p.item.item_id in items],
                briefs=[i for i in row_ids if i in items] if desk == "news" else [],
                rows=[i for i in row_ids if i in items] if desk != "news" else [],
                usual_minutes=usual,
                given_minutes=spent[desk],
                reasons=reasons,
                empty=empty,
            )
        )
    sums = totals(features)
    return EditorialPlan(
        schema_version=SCHEMA_VERSION,
        edition_id=edition.edition_id,
        date=edition.date,
        label=edition.label,
        inputs=_inputs(edition),
        kind="edition" if features else "rundown",
        lead=lead,
        features=[_feature(p) for p in by_weight(features)],
        order=order,
        pairings=pairs,
        rundown=groups,
        rundown_more=more,
        coming_up=coming,
        rundown_reasons=row_reasons(edition, groups),
        desks=desks,
        desk_reasons={i: match[1] for i, match in matches.items()},
        extent=Extent(**sums),
        counts=Counts(features=len(features), rundown=len(row_ids)),
    )
