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
import re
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

#: A page must earn its sheet: a segment that cannot fill this share of the content box is
#: folded into the page before it, grouped with its kind, held, or omitted. A sheet that holds
#: one line is not a page, it is a gap in the paper.
MIN_PAGE_SHARE: Final[float] = 0.22

#: How far a front-page picture may be given up to make room for text: a picture may shrink to
#: this share of its placed height, and never below this many pixels.
PLATE_FLOOR_SHARE: Final[float] = 0.2
PLATE_FLOOR_PX: Final[float] = 90.0

# A page must give the reader somewhere to start: the front page carries at least this
# many lines of body text, and the last page of the edition is not left with one line.
MIN_FRONT_LINES: Final[int] = 8

#: A "start" is readable body, not any line at all. A disclosure, a credit, or a numeral is
#: a stub: it takes lines on the front page without giving the reader anything to read.
STUB_MAX_CHARS: Final[int] = 140
STUB_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"(?ix)("
    r"ethics\s+disclosure|full\s+disclosure|works?\s+at\s+\w+|i\s+work\s+at|"
    r"this\s+is\s+a\s+column|conflict\s+of\s+interest|disclosure:|"
    r"subscribe|sign\s+up|newsletter|photo(?:graph)?\s+by|illustration\s+by|credit:"
    r")"
)
MIN_LAST_LINES: Final[int] = 2

# A step budget is a guard against a defect, not a plan. If it trips, the caller hears it.
MAX_PAGES: Final[int] = 64


@dataclass(frozen=True)
class Item:
    """One source block as the paginator sees it: an index, a kind, a height."""

    block: int
    kind: str
    height: float
    lines: int = 0
    measured: bool = False
    rows: int = 0
    text: str | None = None


@dataclass(frozen=True)
class Fitted:
    """One page: the blocks it holds, the height it uses, and why it stops there."""

    number: int
    blocks: tuple[int, ...]
    used_px: float
    overflow_px: float
    reason: Reason
    shrunk: tuple[tuple[int, float, float], ...] = ()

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


def is_stub(kind: str, text: str | None) -> bool:
    """A disclosure, a credit, or a numeral: lines without a start. One home for the rule."""
    body = (text or "").strip()
    if kind not in ("paragraph", "heading") or len(body) > STUB_MAX_CHARS:
        return False
    return bool(STUB_PATTERN.search(body)) or len(body.split()) <= 3


def _is_stub(item: Item, text: str | None) -> tuple[bool, str]:
    """Is this block a stub that should not count as the reader's start?"""
    body = (text or "").strip()
    if item.kind not in ("paragraph", "heading"):
        return False, ""
    if len(body) > STUB_MAX_CHARS:
        return False, ""
    if STUB_PATTERN.search(body):
        return True, "disclosure"
    if len(body.split()) <= 3:
        return True, "label"
    return False, ""


def _text_lines(blocks: Sequence[int], items: Mapping[int, Item], box: PageBox) -> int:
    return sum(_lines_of(items[block], box) for block in blocks if items[block].kind != "image")


def _owner_kind(owner: Mapping[int, Any], block: int) -> str:
    """The kind of the story a block belongs to. `owner` may carry a record or a tuple."""
    row = owner.get(block)
    if row is None:
        return ""
    if isinstance(row, tuple):
        return str(row[1]) if len(row) > 1 else ""
    return str(getattr(row, "kind", ""))


def earn_pages(
    fit: PageFit,
    *,
    owner: Mapping[int, Any],
    box: PageBox,
    kinds_that_may_be_held: frozenset[str] = frozenset({"closing", "sponsor", "other"}),
) -> PageFit:
    """A boundary does not automatically earn a sheet.

    Each page whose content is thinner than `MIN_PAGE_SHARE` of its capacity is folded into the
    page before it when it fits and belongs to the same piece of material (`page.folded`). If it
    cannot fold and its material is furniture by kind, the page is dropped and its blocks are
    held (`segment.held`), which the caller records as an exclusion. A thin page that is story
    content keeps its sheet and says it is thin (`page.thin`). No page is ever silently dropped.
    """
    findings: list[Finding] = list(fit.findings)
    pages: list[Fitted] = list(fit.pages)
    if not pages:
        return fit
    rebuilt: list[Fitted] = [pages[0]]
    for page in pages[1:]:
        capacity = box.capacity(page.number)
        share = page.used_px / capacity if capacity else 1.0
        if share >= MIN_PAGE_SHARE:
            rebuilt.append(page)
            continue
        previous = rebuilt[-1]
        merged = previous.blocks + page.blocks
        merged_height = previous.used_px + page.used_px
        kinds = {_owner_kind(owner, block) for block in page.blocks}
        previous_kind = _owner_kind(owner, previous.blocks[0])
        # A fold may not make one page straddle two pieces of material: that is worse than a
        # thin page. Same kind only (furniture may join its own kind, never the story).
        foldable = kinds == {previous_kind} or (
            kinds <= kinds_that_may_be_held and previous_kind in kinds
        )
        if not foldable:
            # It cannot fold without straddling two pieces of material. It keeps its sheet and
            # says it is thin: a page is never silently dropped, so the accounting stays whole.
            findings.append(
                Finding(
                    "page.thin",
                    {
                        "page": page.number,
                        "blocks": list(page.blocks),
                        "kinds": sorted(kinds),
                        "px": round(page.used_px, 1),
                        "share": round(share, 3),
                        "why": "thinner than the minimum share and not foldable without straddling",
                    },
                )
            )
            rebuilt.append(page)
            continue
        if merged_height <= box.capacity(previous.number):
            rebuilt[-1] = Fitted(
                number=previous.number,
                blocks=merged,
                used_px=merged_height,
                overflow_px=0.0,
                reason=Reason(
                    "break",
                    "break.folded",
                    {
                        "folded_page": page.number,
                        "blocks": len(page.blocks),
                        "used_px": round(page.used_px, 1),
                    },
                ),
                shrunk=previous.shrunk + page.shrunk,
            )
            findings.append(
                Finding(
                    "page.folded",
                    {
                        "page": page.number,
                        "into": previous.number,
                        "blocks": list(page.blocks),
                        "px": round(page.used_px, 1),
                        "share": round(share, 3),
                    },
                )
            )
            continue
        if kinds <= kinds_that_may_be_held:
            findings.append(
                Finding(
                    "segment.held",
                    {
                        "page": page.number,
                        "blocks": list(page.blocks),
                        "kinds": sorted(kinds),
                        "px": round(page.used_px, 1),
                        "share": round(share, 3),
                        "why": "furniture thinner than a page, and it does not fit elsewhere",
                    },
                )
            )
            continue
        rebuilt.append(page)
    # Renumber after folding or holding.
    numbered = [
        Fitted(
            number=index + 1,
            blocks=page.blocks,
            used_px=page.used_px,
            overflow_px=page.overflow_px,
            reason=page.reason,
            shrunk=page.shrunk,
        )
        for index, page in enumerate(rebuilt)
    ]
    return PageFit(tuple(numbered), tuple(findings))


def paginate(items: Sequence[Item], box: PageBox, *, max_pages: int = MAX_PAGES) -> PageFit:
    """Greedy capacity fill with the boundary rules above. Deterministic, and it advances.

    Progress guarantee: every iteration consumes at least one item or stops with a finding.
    An empty page is never emitted, so a rule that cannot be satisfied cannot loop.
    """
    findings: list[Finding] = []
    pages: list[Fitted] = []
    remaining = list(items)
    by_block = {item.block: item for item in items}

    while remaining:
        if len(pages) >= max_pages:
            findings.append(
                Finding(
                    "pagination.budget-exhausted",
                    {"max_pages": max_pages, "unplaced": len(remaining)},
                )
            )
            break

        page_number = len(pages) + 1
        capacity = box.capacity(page_number)
        blocks: list[int] = []
        placed_images: list[list[float]] = []
        used = 0.0
        shrunk: list[tuple[int, float, float]] = []
        reason: Reason | None = None

        while remaining:
            item = remaining[0]
            height = item.height
            room = capacity - used

            if item.kind == "image":
                limit = capacity * IMAGE_MAX_SHARE
                reserved_for_start = None
                if page_number == 1 and any(row.kind != "image" for row in remaining[1:]):
                    # The front page owes the reader a start: eight lines plus the paragraph
                    # gaps that carry them. The picture gives way; the text never does.
                    reserved_for_start = MIN_FRONT_LINES * box.line_px + 4 * box.para_gap
                    limit = min(limit, max(0.0, capacity - reserved_for_start))
                if height > limit:
                    factor = limit / height if height else 1.0
                    height = limit
                    shrunk.append((item.block, round(factor, 4), round(limit, 1)))
                    findings.append(
                        Finding(
                            "pagination.image-shrunk",
                            {
                                "block": item.block,
                                "max_px": round(limit, 1),
                                "factor": round(factor, 4),
                                "for": (
                                    "front-page-min-lines"
                                    if reserved_for_start is not None
                                    else "image-share"
                                ),
                            },
                        )
                    )

            alone_too_tall = height > capacity
            if height > room and page_number == 1 and item.kind != "image" and placed_images:
                # The front page keeps filling. The picture yields first: shrink the largest
                # placed picture by the shortfall, down to a floor, and try again. The text is
                # never cut and the type is never reduced.
                shortfall = height - room
                for placed in sorted(placed_images, key=lambda row: -row[1]):
                    floor = max(PLATE_FLOOR_PX, placed[2] * PLATE_FLOOR_SHARE)
                    give = min(shortfall, placed[1] - floor)
                    if give <= 0:
                        continue
                    placed[1] -= give
                    used -= give
                    room = capacity - used
                    factor = placed[1] / placed[2] if placed[2] else 1.0
                    shrunk.append((int(placed[0]), round(factor, 4), round(placed[1], 1)))
                    findings.append(
                        Finding(
                            "pagination.image-shrunk",
                            {
                                "block": int(placed[0]),
                                "max_px": round(placed[1], 1),
                                "factor": round(factor, 4),
                                "for": "front-page-text",
                                "gave_up_px": round(give, 1),
                            },
                        )
                    )
                    shortfall -= give
                    if shortfall <= 0:
                        break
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
            if item.kind == "heading" and len(remaining) > 1:
                lookahead = remaining[1].height
                if lookahead > room - height:
                    if not blocks:
                        # The heading is already at the top of an empty page: moving it on
                        # would emit an empty page and never advance. Place it, and say so.
                        blocks.append(item.block)
                        used += height
                        remaining.pop(0)
                        findings.append(
                            Finding(
                                "pagination.heading-orphaned",
                                {
                                    "heading": item.block,
                                    "next": remaining[0].block,
                                    "heading_px": round(height, 1),
                                    "next_px": round(lookahead, 1),
                                    "capacity": round(capacity, 1),
                                },
                            )
                        )
                        reason = Reason(
                            "break",
                            "break.heading-alone",
                            {
                                "heading": item.block,
                                "next": remaining[0].block if remaining else None,
                            },
                        )
                        break
                    reason = Reason(
                        "break",
                        "break.stranded-heading",
                        {"heading": item.block, "needs_px": round(lookahead, 1)},
                    )
                    break

            # A widow: a short paragraph as the last block of a page (not the last page).
            # Only when the page has no room worth keeping: a page that could still hold three
            # lines must take them rather than stop short and leave the box half empty.
            room_for_three = capacity - used >= MIN_END_LINES * box.line_px
            if (
                item.kind == "paragraph"
                and _lines_of(item, box) < MIN_END_LINES
                and blocks
                and len(remaining) > 1
                and used >= capacity * 0.9
                and not room_for_three
                # The front page fills: its job is to give the reader a start, so a short
                # paragraph that fits may end it. Continuation pages keep the widow rule.
                and page_number != 1
                # A short paragraph may end a continuation only once it has eight lines.
                and _text_lines(blocks, by_block, box) >= MIN_FRONT_LINES
            ):
                reason = Reason(
                    "break",
                    "break.widow",
                    {"paragraph": item.block, "lines": _lines_of(item, box)},
                )
                break

            blocks.append(item.block)
            used += height
            if item.kind == "image":
                placed_images.append([float(item.block), height, height])
            remaining.pop(0)

        if not blocks and remaining:
            # No rule consumed anything: make progress and record the exceptional case.
            forced = remaining.pop(0)
            findings.append(
                Finding(
                    "pagination.no-progress",
                    {
                        "block": forced.block,
                        "kind": forced.kind,
                        "height_px": round(forced.height, 1),
                    },
                )
            )
            findings.append(
                Finding(
                    "pagination.block-overflows",
                    {
                        "block": forced.block,
                        "kind": forced.kind,
                        "height_px": round(forced.height, 1),
                        "content_h": round(capacity, 1),
                    },
                )
            )
            blocks.append(forced.block)
            used = forced.height
            reason = Reason("break", "break.single-block", {"block": forced.block})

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

    # The front page owes the reader a start; if the material cannot give it, say so.
    if pages and pages[0].blocks:
        front_lines = _text_lines(pages[0].blocks, by_block, box)
        stubs = [
            {
                "block": block,
                "chars": len(str(by_block[block].text or "")),
                "why": _is_stub(by_block[block], by_block[block].text)[1],
            }
            for block in pages[0].blocks
            if _is_stub(by_block[block], by_block[block].text)[0]
        ]
        readable = sum(
            _lines_of(by_block[block], box)
            for block in pages[0].blocks
            if by_block[block].kind != "image"
            and not _is_stub(by_block[block], by_block[block].text)[0]
        )
        if readable < MIN_FRONT_LINES and (stubs or front_lines < MIN_FRONT_LINES):
            findings.append(
                Finding(
                    "pagination.front-short",
                    {
                        "lines": front_lines,
                        "readable_lines": readable,
                        "target": MIN_FRONT_LINES,
                        "page": pages[0].number,
                        "stub": stubs,
                    },
                )
            )

    # The last page is a page, not a remainder: if a block can move back to fill it, move it.
    if len(pages) > 1:
        last = pages[-1]
        previous = pages[-2]
        if (
            _text_lines(last.blocks, by_block, box) < MIN_LAST_LINES
            and len(previous.blocks) > 1
            and sum(by_block[block].height for block in last.blocks)
            + by_block[previous.blocks[-1]].height
            <= box.capacity(last.number)
        ):
            moved = previous.blocks[-1]
            pages[-2] = Fitted(
                number=previous.number,
                blocks=previous.blocks[:-1],
                used_px=previous.used_px - by_block[moved].height,
                overflow_px=max(
                    0.0, previous.used_px - by_block[moved].height - box.capacity(previous.number)
                ),
                reason=Reason("break", "break.balanced", {"moved": moved, "to": last.number}),
                shrunk=tuple(row for row in previous.shrunk if row[0] != moved),
            )
            pages[-1] = Fitted(
                number=last.number,
                blocks=(moved, *last.blocks),
                used_px=last.used_px + by_block[moved].height,
                overflow_px=last.overflow_px,
                reason=Reason("break", "break.balanced", {"from": previous.number}),
                shrunk=last.shrunk,
            )
        if _text_lines(pages[-1].blocks, by_block, box) < MIN_LAST_LINES:
            findings.append(
                Finding(
                    "pagination.short-page",
                    {
                        "page": pages[-1].number,
                        "lines": _text_lines(pages[-1].blocks, by_block, box),
                    },
                )
            )
    elif pages and _text_lines(pages[0].blocks, by_block, box) < MIN_LAST_LINES:
        findings.append(
            Finding(
                "pagination.short-page",
                {"page": pages[0].number, "lines": _text_lines(pages[0].blocks, by_block, box)},
            )
        )

    return PageFit(tuple(pages), tuple(findings))


def heights_from(items: Mapping[int, float]) -> dict[int, float]:
    """A tiny adapter so a measurement file can be fed straight in."""
    return {int(block): float(height) for block, height in items.items()}


def _groups(
    blocks: Sequence[int], owner: Mapping[int, tuple[str, str, str | None]]
) -> list[list[int]]:
    """Consecutive runs of blocks that belong to the same story."""
    groups: list[list[int]] = []
    for block in blocks:
        if groups and owner[block][0] == owner[groups[-1][0]][0]:
            groups[-1].append(block)
        else:
            groups.append([block])
    return groups


def split_at_boundaries(
    pages: Sequence[Fitted],
    *,
    owner: Mapping[int, tuple[str, str, str | None]],
    heights: Mapping[int, float],
    box: PageBox,
) -> tuple[Fitted, ...]:
    """A page holds one piece of material: a boundary inside a page starts a new page.

    `owner` maps a block to the story it belongs to: `(story key, kind, title)`. A page whose
    blocks belong to one owner keeps its own break reason. A page that straddles a
    boundary is cut at the boundary: the second piece moves to a page of its own with
    `break.segment-start` naming the material, so a page cannot print one story under
    another story's head.

    Cutting a page only ever shortens it, so a split cannot push a page over its box.
    Numbers are reassigned in reading order, and each page's use and capacity follow
    its new position (the front page has less room than a continuation).
    """
    limits = {block: max_px for page in pages for block, _factor, max_px in page.shrunk}

    def height_of(block: int) -> float:
        return limits.get(block, heights[block])

    rows: list[tuple[tuple[int, ...], Reason, tuple[tuple[int, float, float], ...]]] = []
    for page in pages:
        groups = _groups(page.blocks, owner)
        if len(groups) == 1:
            rows.append((page.blocks, page.reason, page.shrunk))
            continue
        for position, group in enumerate(groups):
            blocks = tuple(group)
            kept = tuple(row for row in page.shrunk if row[0] in set(group))
            if position == 0:
                rows.append((blocks, page.reason, kept))
                continue
            _story, kind, title = owner[group[0]]
            rows.append(
                (
                    blocks,
                    Reason(
                        "break",
                        "break.segment-start",
                        {"at": group[0], "kind": kind, "title": title},
                    ),
                    kept,
                )
            )

    out: list[Fitted] = []
    for number, (blocks, reason, shrunk) in enumerate(rows, start=1):
        used = sum(height_of(block) for block in blocks)
        out.append(
            Fitted(
                number=number,
                blocks=blocks,
                used_px=used,
                overflow_px=max(0.0, used - box.capacity(number)),
                reason=reason,
                shrunk=shrunk,
            )
        )
    return tuple(out)
