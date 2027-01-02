"""The rundown group registry: rows from the kind-policy table, and the one lookup."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import Field

from . import kind_policy
from .common import CuratedModel, ItemKind


class RundownGroupRow(CuratedModel):
    """One rundown group: its id, in print order, and the item kinds it holds."""

    group_id: str = Field(min_length=1)
    kinds: tuple[ItemKind, ...] = Field(min_length=1)


def default_rundown_groups(path=None) -> tuple[RundownGroupRow, ...]:
    """The shared groups derived from the kind-policy rows, in row order."""
    order: list[str] = []
    kinds: dict[str, list[str]] = {}
    for row in kind_policy.rows(path):
        if row.rundown_group is None:
            continue
        if row.rundown_group not in kinds:
            order.append(row.rundown_group)
            kinds[row.rundown_group] = []
        kinds[row.rundown_group].append(row.kind)
    return tuple(RundownGroupRow(group_id=gid, kinds=tuple(kinds[gid])) for gid in order)


# why: shared fallback for style-less editor callers; style rows override · C1 dedupe
DEFAULT_RUNDOWN_GROUPS: tuple[RundownGroupRow, ...] = default_rundown_groups()


def group_of_kind(groups: Sequence[RundownGroupRow], kind: str) -> str | None:
    """The rundown group an item kind sits in, from the one shared registry."""
    return next((group.group_id for group in groups if kind in group.kinds), None)


def default_group_id(groups: Sequence[RundownGroupRow]) -> str:
    """The group an unknown kind falls back to: the registry's first group."""
    if not groups:
        raise ValueError("the rundown group registry is empty")
    return groups[0].group_id
