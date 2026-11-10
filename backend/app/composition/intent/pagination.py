"""Pagination: place blocks into pages by measured height, with stated boundaries.

S1 broke pages by block count, so a "continuation" could be 3,814px tall. This module
breaks pages by **capacity** (`geometry.PageBox.content_h`) and by **reading boundary**:

* a paragraph is atomic — it is placed whole or pushed whole;
* a heading is never left at the foot of a page: it moves to the next page with what it
  introduces;
* a page does not end on a widow: a paragraph whose placed height is under
  `geometry.MIN_END_LINES` lines is pushed to the next page (unless it is the last page);
* a picture taller than the content box is shrunk to the box, per an allowed rule, and the
  shrink is recorded — it is never clipped;
* a text block taller than the content box alone is placed alone on its own page with the
  overflow **recorded** (`pagination.block-overflows`): refusing is allowed, silence is not.

Every decision carries a `Reason` so the break is auditable, and the caller re-measures
after placing (`report.py` runs the loop); this module never assumes its estimate was right.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final

from app.composition.intent.geometry import MIN_END_LINES, PageBox
from app.composition.intent.terms import Finding, Reason

# Fraction of the content box a picture may occupy before it is shrunk. Pictures are one
# gesture, not the page: leaving room for the caption and the next block is deliberate.
IMAGE_MAX_SHARE: Final[float] = 0.55

# A widow rule only applies near the foot of a full page. Applied to every page it turns
# a run of short paragraphs into one paragraph per page, which is a worse page, not a
# better one: the page must be at least this full before a short last block is pushed.
WIDOW_FILL_SHARE: Final[float] = 0.6


@dataclass(frozen=True)
class Item:
    """One source block as the paginator sees it: an index, a kind, a height."""

    block: int
    kind: str
    height: float
    lines: int = 0
    measured: bool = False
    rows: int = 0


@dataclass(frozen=True)
class Fitted:
    """One page: the blocks it holds, the height it uses, and why it stops there."""

    number: int
    blocks: tuple[int, ...]
    used_px: float
    overflow_px: float
    reason: Reason
    shrunk: tuple[tuple[int, float], ...] = ()

    @property
    def fits(self) -> bool:
        return self.overflow_px <= 0.5

    def as_dict(self) -> dict[str, Any]:
        return {
            "number": self.number,
            "blocks": list(self.blocks),
            "used_px": round(self.used_px, 1),
            "overflow_px": round(self.overflow_px, 1),
            "fits": self.fits,
            "reason": self.reason.as_dict(),
            "shrunk": [list(row) for row in self.shrunk],
        }


@dataclass(frozen=True)
class PageFit:
    pages: tuple[Fitted, ...]
    findings: tuple[Finding, ...] = field(default_factory=tuple)

    @property
    def fits(self) -> bool:
        return all(page.fits for page in self.pages)


def estimate_height(kind: str, text: str | None, box: PageBox, *, rows: int = 0) -> float:
    """A deterministic first estimate; the browser measurement replaces it."""
    if kind == "image":
        return box.content_h * 0.4
    if kind == "list":
        return rows * box.line_px * 2 + box.para_gap
    chars = len(text or "")
    lines = max(1, math.ceil(chars / box.chars_per_line))
    if kind == "heading":
        return lines * box.font_px * 1.2 + box.para_gap
    return lines * box.line_px + box.para_gap


def _lines_of(item: Item, box: PageBox) -> int:
    return item.lines or max(1, round(item.height / box.line_px))


def paginate(items: Sequence[Item], box: PageBox) -> PageFit:
    """Greedy capacity fill with the boundary rules above. Deterministic."""
    findings: list[Finding] = []
    pages: list[Fitted] = []
    remaining = list(items)

    while remaining:
        capacity = box.capacity(len(pages) + 1)
        blocks: list[int] = []
        used = 0.0
        shrunk: list[tuple[int, float]] = []
        reason: Reason | None = None

        while remaining:
            item = remaining[0]
            height = item.height
            room = capacity - used

            if item.kind == "image":
                limit = capacity * IMAGE_MAX_SHARE
                if height > limit:
                    factor = limit / height if height else 1.0
                    height = limit
                    shrunk.append((item.block, round(factor, 4)))
                    findings.append(
                        Finding(
                            "pagination.image-shrunk",
                            {
                                "block": item.block,
                                "max_px": round(limit, 1),
                                "factor": round(factor, 4),
                            },
                        )
                    )

            alone_too_tall = height > capacity
            if alone_too_tall:
                if blocks:
                    reason = Reason(
                        "break",
                        "break.block-too-tall",
                        {"next": item.block, "height_px": round(height, 1)},
                    )
                    break
                blocks.append(item.block)
                used = height
                remaining.pop(0)
                findings.append(
                    Finding(
                        "pagination.block-overflows",
                        {
                            "block": item.block,
                            "kind": item.kind,
                            "height_px": round(height, 1),
                            "content_h": round(capacity, 1),
                        },
                    )
                )
                reason = Reason(
                    "break",
                    "break.single-block",
                    {"block": item.block, "height_px": round(height, 1)},
                )
                break

            if height > room:
                reason = Reason(
                    "break",
                    "break.capacity",
                    {"next": item.block, "needed_px": round(height, 1), "room_px": round(room, 1)},
                )
                break

            # A heading must not be the last thing on a page: it would introduce nothing.
            if item.kind == "heading" and item is not remaining[-1]:
                lookahead = remaining[1].height
                if lookahead > room - height:
                    reason = Reason(
                        "break",
                        "break.stranded-heading",
                        {"heading": item.block, "needs_px": round(lookahead, 1)},
                    )
                    break

            # A widow: a short paragraph as the last block of a page (not the last page).
            if (
                item.kind == "paragraph"
                and _lines_of(item, box) < MIN_END_LINES
                and blocks
                and len(remaining) > 1
                and used >= capacity * WIDOW_FILL_SHARE
            ):
                reason = Reason(
                    "break",
                    "break.widow",
                    {"paragraph": item.block, "lines": _lines_of(item, box)},
                )
                break

            blocks.append(item.block)
            used += height
            remaining.pop(0)

        if reason is None:
            reason = Reason("break", "break.source-exhausted", {"blocks": len(blocks)})

        overflow = max(0.0, used - capacity)
        pages.append(
            Fitted(
                number=len(pages) + 1,
                blocks=tuple(blocks),
                used_px=used,
                overflow_px=overflow,
                reason=reason,
                shrunk=tuple(shrunk),
            )
        )

    return PageFit(tuple(pages), tuple(findings))


def heights_from(items: Mapping[int, float]) -> dict[int, float]:
    """A tiny adapter so a measurement file can be fed straight in."""
    return {int(block): float(height) for block, height in items.items()}
