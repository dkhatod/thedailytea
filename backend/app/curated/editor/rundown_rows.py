"""Group the editor's unplaced items into the style's or registry's rundown groups."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts import kind_policy
from app.curated.contracts.editorial import RundownGroup
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.rundown_groups import (
    RundownGroupRow,
    default_group_id,
    group_of_kind,
)


def grouped_rows(
    registry: Sequence[RundownGroupRow],
    pool: Sequence[ItemFacts],
    placed: Mapping[str, object] | set[str],
) -> list[RundownGroup]:
    """The remaining items in registry order; ungrouped rows take their policy or first group."""
    group_ids = [group.group_id for group in registry]
    buckets: dict[str, list[str]] = {gid: [] for gid in group_ids}
    for item in pool:
        if item.item_id in placed:
            continue
        gid = group_of_kind(registry, item.kind)
        if gid is None:
            row = kind_policy.row_for(item.kind)
            gid = row.rundown_group if row is not None else kind_policy.fallback().rundown_group
        if gid is None:
            continue
        if gid not in buckets:
            gid = default_group_id(registry)
        buckets[gid].append(item.item_id)
    return [RundownGroup(group_id=gid, item_ids=buckets[gid]) for gid in group_ids if buckets[gid]]
