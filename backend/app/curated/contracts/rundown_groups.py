"""One contract-owned kind→rundown-group relation, read by editor and flow alike."""

from __future__ import annotations

from collections.abc import Mapping

from .common import ItemKind

RUNDOWN_GROUPS: Mapping[str, tuple[ItemKind, ...]] = {
    "read": ("article", "event"),
    "watch": ("video", "episode"),
    "listen": ("album", "track", "podcast"),
}
GROUP_ORDER: tuple[str, ...] = ("read", "watch", "listen")

_GROUP_OF_KIND: Mapping[str, str] = {
    kind: group for group, kinds in RUNDOWN_GROUPS.items() for kind in kinds
}


def group_of_kind(kind: str) -> str:
    """The rundown group a kind prints in; an ungrouped kind falls back to read."""
    return _GROUP_OF_KIND.get(kind, "read")
