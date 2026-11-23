"""The contract for a scored place to cut a reading body.

The facts builder states these breaks; the flow and the critic read them from
`ItemFacts.breaks` (ADR-0088 amendment 10 §3).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from pydantic import Field

from .common import CuratedModel, JsonScalar


class BreakReason(CuratedModel):
    """One stated reason for a break's score, with the values that made it."""

    code: str
    params: Mapping[str, JsonScalar] = Field(default_factory=dict)


class Break(CuratedModel):
    """A place a preview may end, after a block, with its score and stated reasons."""

    after_block: int
    words_before: int
    minutes_after: int
    score: int
    reasons: tuple[BreakReason, ...] = ()


def divider_block_problem(block: Any) -> str | None:
    """The reason a body block breaks the divider rule, or None when it keeps it."""
    if block.kind == "divider":
        content = (block.text, block.items, block.by, block.level, block.picture)
        if any(value not in (None, "", []) for value in content):
            return "a divider carries no content"
    elif block.divider_copies is not None:
        return "only a divider states how many marks it replaced"
    return None
