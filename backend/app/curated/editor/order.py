"""The reading order, the pairings, the rundown and the items still to come.

Three of design §2's signals are made here, and none of them invents a word:

- **Tempo.** Fast at the front, slow in the middle, fast at the back. A slow item
  is a long article; a notice is fast however long the video it announces is,
  because a reader scans it. The lead takes the cover, so it leads the order
  (design §12.2: importance and order are two outputs, and the lead is both).
- **Adjacency.** A pairing sets a feature beside another item from the same maker,
  or another item of the same kind from the same day, under the page kit's two
  headings. Its items leave the rundown, which is why the editor decides it and
  the composer only places it (plan §2.10).
- **An end.** The rundown carries every item that is not a feature, grouped by how
  the reader will spend the time; the upcoming items print in the end panel.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.curated.contracts.bid_terms import BidTerm
from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import Pairing, RundownGroup, RundownMore
from app.curated.contracts.eligibility import EligibilityRules
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form import form_of
from app.curated.contracts.score import art_capacity

from .batches import aired_by
from .constants import (
    COMING_UP_KINDS,
    FAST_MINUTES,
    FEATURES_PER_SITTING,
    GROUP_ORDER,
    PAIRING_ITEMS,
    RUNDOWN_GROUPS,
    SITTING_MINUTES,
)
from .eligibility import eligibility_of
from .modes import minutes, printed_cost
from .signals import pool_cadence, score
from .treatment import may_feature, row_reason
from .types import Edition, Placement


def reading_order(features: Sequence[Placement], lead: str) -> list[str]:
    """The features in the order the paper reads them: fast, slow, fast."""
    fast = sorted(
        (placement for placement in features if not is_slow(placement.item)),
        key=lambda placement: (minutes(placement.item), placement.item.item_id),
    )
    slow = sorted(
        (placement for placement in features if is_slow(placement.item)),
        key=lambda placement: (minutes(placement.item), placement.item.item_id),
    )
    half = len(fast) // 2
    order = [placement.item.item_id for placement in fast[:half]]
    order += [placement.item.item_id for placement in slow]
    order += [placement.item.item_id for placement in fast[half:]]
    if lead in order:
        order.remove(lead)
        order.insert(0, lead)
    return order


def is_slow(item: ItemFacts) -> bool:
    """A long article is a slow item; everything else is fast to read or to scan."""
    return item.kind == "article" and minutes(item) > FAST_MINUTES


def pairings(
    features: Sequence[Placement],
    order: Sequence[str],
    pool: Sequence[ItemFacts],
    coming_up: Sequence[str],
    edition: Edition,
) -> list[Pairing]:
    """One pairing per feature at most, from the items the edition did not feature.

    A source the reader put on `list_only` is never a partner: its row is where the
    paper says why, and a pairing line states no reason (editor.treatment).
    """
    featured = {placement.item.item_id for placement in features}
    taken = set(featured) | set(coming_up)
    by_id = {item.item_id: item for item in pool}
    found: list[Pairing] = []
    for item_id in order:
        feature = by_id[item_id]
        partners = _partners(
            feature,
            [item for item in pool if item.item_id not in taken and may_feature(item, edition)],
        )
        if not partners:
            continue
        heading = "creator" if _shares_maker(feature, partners[0]) else "kind_day"
        chosen = [item.item_id for item in partners][:PAIRING_ITEMS]
        found.append(Pairing(feature_id=item_id, heading_kind=heading, item_ids=chosen))
        taken.update(chosen)
    return found


def _partners(feature: ItemFacts, candidates: list[ItemFacts]) -> list[ItemFacts]:
    """The items that may travel beside a feature: the same maker first, then the same day."""
    same_maker = [item for item in candidates if _shares_maker(feature, item)]
    if same_maker:
        return same_maker
    return [item for item in candidates if _same_kind_and_day(feature, item)]


def _shares_maker(feature: ItemFacts, other: ItemFacts) -> bool:
    """The same creator, or another part of the same series (page kit §5 "pairing")."""
    if feature.creator.creator_id == other.creator.creator_id:
        return True
    return feature.series_id is not None and feature.series_id == other.series_id


def _same_kind_and_day(feature: ItemFacts, other: ItemFacts) -> bool:
    """`Also out today`: the same kind, and the same day the paper is for."""
    if feature.kind != other.kind:
        return False
    if feature.when is None or other.when is None:
        return False
    return feature.when.at.date() == other.when.at.date()


def rundown(
    pool: Sequence[ItemFacts],
    features: Sequence[Placement],
    pairing_list: Sequence[Pairing],
    coming_up: Sequence[str],
) -> list[RundownGroup]:
    """Every remaining item, grouped by how the reader will spend the time."""
    placed = {placement.item.item_id for placement in features}
    placed |= {item_id for pairing in pairing_list for item_id in pairing.item_ids}
    placed |= set(coming_up)
    groups: list[RundownGroup] = []
    for group_id in GROUP_ORDER:
        kinds = RUNDOWN_GROUPS[group_id]
        rows = [item.item_id for item in pool if item.item_id not in placed and item.kind in kinds]
        if rows:
            groups.append(RundownGroup(group_id=group_id, item_ids=rows))
    return groups


def row_reasons(
    edition: Edition,
    groups: Sequence[RundownGroup],
    eligibility: EligibilityRules | None = None,
) -> dict[str, Reason]:
    """Why a held-back rundown row is a row: the fact the paper could not trust.

    A rundown row normally needs no reason: it is there because the edition ran out of
    room, which the reader sees. A commerce row is held back by the form rule, and three
    more rows are held back for a stated reason instead —
    an item whose length is outside `facts.words`' bounds (DK0393), one the generic
    adapter built from the envelope alone (`facts.adapters.generic`, plan §8.0), and one
    whose source the reader put on `list_only` (`editor.treatment`) — and the plan says
    which, so the row can print why it is not a feature (ADR-0093).
    """
    by_id = {item.item_id: item for item in edition.pool}
    found: dict[str, Reason] = {}
    for group in groups:
        for item_id in group.item_ids:
            item = by_id.get(item_id)
            if item is None:
                continue
            verdict = eligibility_of(item, eligibility)
            if form_of(item) == "commerce":
                # The editor's form rule: a deals post stays a row and names why.
                found[item_id] = Reason(
                    kind="editor", code="lead_refused", params={"form": "commerce"}
                )
            elif not verdict.eligible and verdict.reason is not None:
                # A form-refused story runs as a row and states why. A refused PICTURE
                # does not put its item here: the art is refused, not the story, so a
                # pictureless feature is still a feature and carries no rundown reason.
                found[item_id] = verdict.reason
            elif (held := row_reason(item, edition)) is not None:
                found[item_id] = held
            elif item.length_issue is not None:
                found[item_id] = Reason(kind="limit", code="length.implausible")
            elif item.generic:
                found[item_id] = Reason(kind="limit", code="facts.generic")
    return found


def capped_rows(
    groups: Sequence[RundownGroup],
    pool: Sequence[ItemFacts],
    edition: Edition,
    *,
    cap: int,
    bids: Sequence[BidTerm],
    cadence: Mapping[str, int] | None = None,
    eligibility: EligibilityRules | None = None,
) -> tuple[list[RundownGroup], list[RundownMore]]:
    """The rundown cut to `cap` rows, and one line per source for the rest (owner §8.0).

    The rows kept are the best by the selector's own weight, so a small rundown holds what
    the paper would have featured next rather than the tail of the pool. They print in the
    pool's order inside their group — the reader's familiar order, newest first — because
    the cap decides *membership* and not emphasis.

    Every item stays reachable: the rest is grouped by source, in the pool's order, and
    each group becomes one `RundownMore` row the reader can open. The remainder is stated
    largest first, so the line that stands for the most items leads.

    `cadence` is the table this edit already measured; the rundown's scores reuse it
    instead of measuring the pool again (ADR-0108).
    """
    by_id = {item.item_id: item for item in pool}
    flat = [item_id for group in groups for item_id in group.item_ids]
    if len(flat) <= cap:
        return list(groups), []
    table = cadence if cadence is not None else pool_cadence(edition.pool)
    sitting = SITTING_MINUTES[edition.preset.time]
    weights = {
        item_id: score(by_id[item_id], edition, remaining=sitting, cadence=table, bids=bids)[0]
        for item_id in flat
    }
    order = {item_id: index for index, item_id in enumerate(flat)}
    # A form the editor refused from the reading pages is the reason this item is a row.
    # Keep it as a row when the cap cuts the rundown: a source line in More would lose
    # both the title and the reason the reader is owed.
    refused = [
        item_id
        for item_id in flat
        if (verdict := eligibility_of(by_id[item_id], eligibility)).reason is not None
        and not verdict.eligible
    ][: max(cap, 0)]
    # An episode that aired by the morning holds its row (D17, 1 Dec 2026: Watching
    # prints what aired). It is the day's own material, and a source line in More is
    # where a reader loses it: the fact is typed, so no desk is named here. The cap still
    # binds and the day's material takes its slots first — a refused row keeps its reason
    # on the row, in the room that is left.
    aired = [item_id for item_id in flat if aired_by(by_id[item_id], edition.date)][: max(cap, 0)]
    kept = set(aired)
    kept.update(refused[: max(cap - len(kept), 0)])
    kept.update(
        sorted(
            (item_id for item_id in flat if item_id not in kept),
            key=lambda item_id: (-weights[item_id], order[item_id]),
        )[: max(cap - len(kept), 0)]
    )
    trimmed = [
        RundownGroup(
            group_id=group.group_id,
            item_ids=[item_id for item_id in group.item_ids if item_id in kept],
            features=list(group.features),
        )
        for group in groups
    ]
    rest = [item_id for item_id in flat if item_id not in kept]
    return [group for group in trimmed if group.item_ids], _remainder(rest, by_id)


def _remainder(rest: Sequence[str], by_id: Mapping[str, ItemFacts]) -> list[RundownMore]:
    """One line per source, for the items the rundown was too small to list."""
    grouped: dict[str, list[str]] = {}
    names: dict[str, str] = {}
    for item_id in rest:
        item = by_id[item_id]
        grouped.setdefault(item.source_id, []).append(item_id)
        names.setdefault(item.source_id, item.outlet or item.creator.name)
    rows = [
        RundownMore(
            source_id=source_id,
            source_name=names[source_id],
            count=len(item_ids),
            item_ids=item_ids,
        )
        for source_id, item_ids in grouped.items()
    ]
    return sorted(rows, key=lambda row: (-row.count, row.source_name, row.source_id))


def row_minutes(pool: Sequence[ItemFacts], groups: Sequence[RundownGroup]) -> Mapping[str, int]:
    """The minutes a rundown edition holds, group by group (page kit §5 "In all").

    A rundown edition prints no feature, so nothing of it is priced by a mode: each
    row states its own length, and the cover's minutes line is what those rows add up
    to. Grouped by the sheet the reader spends the time on, which is how the paper
    says it. A row that states no length adds nothing, and is never guessed at.
    """
    by_id = {item.item_id: item for item in pool}
    return {
        group.group_id: sum(
            minutes(by_id[item_id]) for item_id in group.item_ids if item_id in by_id
        )
        for group in groups
    }


def coming_up_items(
    pool: Sequence[ItemFacts], features: Sequence[Placement], edition: Edition
) -> list[str]:
    """The items the end panel announces, in the pool's own order.

    A `list_only` source is never announced: it prints as a rundown row, which is
    where the reader finds it and where the paper says why (editor.treatment).
    """
    featured = {placement.item.item_id for placement in features}
    return [
        item.item_id
        for item in pool
        if item.kind in COMING_UP_KINDS
        and item.item_id not in featured
        and may_feature(item, edition)
    ]


@dataclass(frozen=True)
class LeadChoice:
    """One placement the cover may lead with, and the typed reason it qualifies."""

    item_id: str
    reason: Reason


def eligible_leads(
    placements: Sequence[Placement], eligibility: EligibilityRules | None = None
) -> tuple[LeadChoice, ...]:
    """Every placement the lead cascade would consider, in alcove-score order.

    Length does not decide the lead (owner decision 4, amendment 10). When a day
    has reading features or a notice the reader marked, all of them are eligible; a
    day of unmarked notices opens on a pictured one if it has one, else on the
    heaviest. The judge may choose any of these placements; the record states the
    item, the rule that admitted it, its weight and its minutes, so a lighter lead
    is visible rather than hidden by a floor. The long sitting's feature count is
    the one bound on how many choices one day emits.
    """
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
    elif any(
        placement.item.picture is not None
        and eligibility_of(placement.item, eligibility).picture_ok
        for placement in placements
    ):
        pool = [
            placement
            for placement in placements
            if placement.item.picture is not None
            and eligibility_of(placement.item, eligibility).picture_ok
        ]
        rule = "pictured_notice"
    else:
        pool, rule = list(placements), "heaviest_notice"
    cap = FEATURES_PER_SITTING["long"]
    # One authority owns the alcove item. The art director owns its treatment, but a
    # story with an honest plate earns more affordance than the same words without one.
    scored = [(placement, art_capacity(placement.item.picture)) for placement in pool]
    scored.sort(key=lambda one: (-(one[0].weight * one[1]), one[0].item.item_id))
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


def by_weight(placements: Sequence[Placement]) -> list[Placement]:
    """Features in importance order, which is not the reading order (design §12.2)."""
    return sorted(placements, key=lambda placement: (-placement.weight, placement.item.item_id))


def totals(
    features: Sequence[Placement],
    *,
    words_per_minute: int = 238,
) -> Mapping[str, float]:
    """The features' printed minutes, as the cover states them (design §12.5).

    The ledger's cost rule is the only one that prices a feature, so the cover, the
    desks and the item lines cannot part company. Watching and listening are stated
    for later and stay whole minutes.
    """
    sums: dict[str, float] = {"read": 0.0, "watch": 0.0, "listen": 0.0}
    for placement in features:
        length = placement.item.length
        if length is None:
            continue
        if length.unit == "read":
            sums["read"] += printed_cost(placement.item, placement.mode, words_per_minute)
        else:
            sums[length.unit] += length.value
    return sums
