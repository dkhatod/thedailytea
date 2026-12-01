"""The pairing items the paper cannot print beside their feature, and where they go (§8.0).

One author for the hand-back: a video lead's cover that cannot hold its pairing and a main's
page that refuses it both hand the items to the rundown here, and the plan states the reason.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan, Feature, RundownGroup
from app.curated.contracts.facts import ItemFacts

from .section_types import Built

#: The rundown group each item kind sits in (the editor's `RUNDOWN_GROUPS`, which flow may not
#: import; `test_curated_cover_pairing` holds the two equal).
GROUP_OF_KIND = {
    "article": "read",
    "video": "watch",
    "episode": "watch",
    "album": "listen",
    "track": "listen",
    "podcast": "listen",
    "event": "read",
}


def with_returned(
    plan: EditorialPlan, facts: Mapping[str, ItemFacts], returned: Sequence[str]
) -> list[RundownGroup]:
    """The plan's rundown groups, and the items the cover could not hold as rows in them.

    A video lead's pairing the cover could not print is not in any group, because the editor
    left it out of the rundown to pair it (§8.0, 16 November). It prints as an ordinary row in
    its kind's group, so no item is lost and none is printed twice.
    """
    groups = {group.group_id: list(group.item_ids) for group in plan.rundown}
    listed = {item_id for ids in groups.values() for item_id in ids}
    for item_id in returned:
        if item_id not in listed:
            kind = facts[item_id].kind
            groups.setdefault(GROUP_OF_KIND.get(kind, "read"), []).append(item_id)
    by_id = {group.group_id: group for group in plan.rundown}
    order = [*(g.group_id for g in plan.rundown), *(g for g in groups if g not in by_id)]
    return [
        RundownGroup(group_id=gid, item_ids=groups[gid], features=by_id[gid].features)
        if gid in by_id
        else RundownGroup(group_id=gid, item_ids=groups[gid])
        for gid in order
    ]


def hand_back(state: Built, feature: Feature) -> list[str]:
    """Hand a feature's paired items to the rundown, and state it on the plan.

    A pairing the paper cannot print beside its feature is not a pairing that printed: its
    items print as ordinary rows and the plan states one reason naming the feature and them,
    so a reader of the plan never has to guess which of `plan.pairings` printed (B1b-2's
    finding: the plan outlived the line).
    """
    handed = [
        item_id
        for pairing in state.plan.pairings
        if pairing.feature_id == feature.item_id
        for item_id in pairing.item_ids
        if item_id in state.facts
    ]
    if handed:
        state.pairing_returns.append(
            Reason(
                kind="layout",
                code="pairing.returned",
                params={"feature": feature.item_id, "items": ",".join(handed)},
            )
        )
    return handed
