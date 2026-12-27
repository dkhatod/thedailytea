"""The body's edge rule for an author's section break.

A break at the first or last block separates nothing: it is ornament at a column edge,
not a section the author made. Consecutive breaks become one. The facts keep a built
body this way, and a page that derives a body from facts keeps it the same way.
"""

from __future__ import annotations

from collections.abc import Sequence

from .blocks import BodyBlock


def without_edge_dividers(blocks: Sequence[BodyBlock]) -> list[BodyBlock]:
    """One author break per run, and none where a body starts or ends."""
    kept: list[BodyBlock] = []
    for block in blocks:
        if block.kind != "divider":
            kept.append(block)
            continue
        if not kept:
            continue
        if kept[-1].kind == "divider":
            previous = kept[-1]
            kept[-1] = previous.model_copy(
                update={
                    "divider_copies": (previous.divider_copies or 1) + (block.divider_copies or 1)
                }
            )
        else:
            kept.append(block)
    while kept and kept[-1].kind == "divider":
        kept.pop()
    return kept
