"""A briefing desk's briefs stop where the editor says: its reads, then its count.

Owner, D149: a desk's front is reads and its list is briefs (`flow/reading_front.py`), and
turning Long reads off never demotes the day's best articles to rows (`flow/deskflow.py`).
ADR-0100 keeps the stops: a briefing's count is `BRIEFS_PER_DESK` (or its share of the minutes,
whichever is smaller) and the rest prints as that desk's "N more" line. A story the desk cannot
print as a read or under that count would be committed to a page that never comes — its
`editorial.order` promises it once — so the plan seats only what the desk prints (the reads,
then the strongest briefs), caps its rundown briefs to the slots its demoted features leave,
and returns the rest to the pool to wait in More as candidates (`desk.<id>.left`).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence

from app.curated.contracts.editorial import RundownGroup
from app.curated.contracts.reads import ReadCandidate, choose_reads, read_allowance
from app.curated.contracts.style import Style

from .constants import BRIEFS_PER_DESK
from .modes import printed_cost
from .order import by_weight
from .types import Edition, Placement


def briefing_caps(
    desk_ids: Sequence[str],
    shares: Mapping[str, int],
    desk_meta: Mapping[str, tuple[str, str]],
) -> dict[str, int]:
    """The brief count each briefing desk is held to: the constant, or its share if smaller."""
    return {
        desk: min(BRIEFS_PER_DESK, max(1, shares.get(desk, 0)))
        for desk in desk_ids
        if desk_meta[desk][1] == "briefing"
    }


def seat_briefing_features(
    features: Sequence[Placement],
    *,
    style: Style,
    edition: Edition,
    membership: Mapping[str, str],
    desk_ids: Sequence[str],
    desk_meta: Mapping[str, tuple[str, str]],
    shares: Mapping[str, int],
    lead: str | None,
    cuts: Mapping[str, object],
    words_per_minute: int,
) -> tuple[list[Placement], dict[str, int], set[str]]:
    """Drop the features a briefing desk cannot print; state the brief slots its reads leave.

    The reads are chosen with the flow's own rule (`contracts.reads.choose_reads` over the
    same printed price and room), so the plan commits exactly the stories `reading_front`
    prints as reads. The strongest other features up to the desk's brief stop print as briefs;
    the rest are not seated and wait in More as candidates (never paired beside a feature).
    """
    caps = briefing_caps(desk_ids, shares, desk_meta)
    if not caps:
        return list(features), {}, set()
    depth = edition.preset.time
    by_desk: dict[str, list[Placement]] = defaultdict(list)
    for placement in features:
        by_desk[membership[placement.item.item_id]].append(placement)
    reserved: dict[str, int] = {}
    dropped: set[str] = set()
    for desk_id, cap in caps.items():
        members = by_weight(by_desk.get(desk_id, ()))
        pours = [
            placement for placement in members if placement.mode == "full" and placement.item.body
        ]
        reads = set(
            choose_reads(
                [
                    ReadCandidate(
                        item_id=placement.item.item_id,
                        weight=placement.weight,
                        minutes=printed_cost(
                            placement.item,
                            placement.mode,
                            words_per_minute,
                            cut=cuts.get(placement.item.item_id),
                        ),
                    )
                    for placement in pours
                ],
                allowance=read_allowance(style, desk_id, depth),
                room=float(shares.get(desk_id, 0)),
            )
        )
        briefs = [
            placement
            for placement in members
            if placement.item.item_id not in reads and placement.item.item_id != lead
        ]
        reserved[desk_id] = min(len(briefs), cap)
        dropped.update(placement.item.item_id for placement in briefs[cap:])
    return [one for one in features if one.item.item_id not in dropped], reserved, dropped


def capped_briefs(
    groups: Sequence[RundownGroup],
    pool: Sequence[object],
    membership: Mapping[str, str],
    shares: Mapping[str, int],
    *,
    desk_ids: Sequence[str],
    desk_meta: Mapping[str, tuple[str, str]],
    reserved: Mapping[str, int] | None = None,
) -> tuple[list[RundownGroup], dict[str, list[str]], dict[str, int]]:
    """A briefing desk's briefs, cut to its cap; the rest keyed by the desk that dropped them.

    A briefing is a quick format, so its page is sized by a count and not by the sitting
    (`constants.BRIEFS_PER_DESK`). The cap is the smaller of that constant and the desk's
    share of the minutes: a one-minute brief is what a share buys at the least, so a
    five-minute sitting never lists ten. `reserved` is the slots the desk's demoted features
    already take, so the rows and the demoted features together never exceed the stop. Returns
    the groups without the dropped rows, the dropped ids by desk, and the cap each briefing
    desk was held to.
    """
    caps = briefing_caps(desk_ids, shares, desk_meta)
    if not caps:
        return list(groups), {}, {}
    slots = {desk: max(0, cap - (reserved or {}).get(desk, 0)) for desk, cap in caps.items()}
    listed: Counter[str] = Counter()
    dropped: dict[str, list[str]] = defaultdict(list)
    for group in groups:
        for item_id in group.item_ids:
            desk = membership[item_id]
            if desk not in slots:
                continue
            listed[desk] += 1
            if listed[desk] > slots[desk]:
                dropped[desk].append(item_id)
    removed = {item_id for ids in dropped.values() for item_id in ids}
    kept = [
        group.model_copy(update={"item_ids": [i for i in group.item_ids if i not in removed]})
        for group in groups
    ]
    return [group for group in kept if group.item_ids], dict(dropped), caps
