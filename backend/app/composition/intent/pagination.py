"""Pagination: place blocks into pages by measured height, with stated boundaries.

S1 broke pages by block count, so a "continuation" could be 3,814px tall. This module
breaks pages by **capacity** (`geometry.PageBox.content_h`) and by **reading boundary**:

* a paragraph is atomic — it is placed whole or pushed whole;
* a heading is never left at the foot of a page: it moves to the next page with what it
  introduces;
* a page does not end on a widow: a paragraph whose placed height is under
  `geometry.MIN_END_LINES` lines is pushed to the next page (unless it is the last page);
* a picture prints at the height `geometry.PageBox.picture_box` gives it: whole at the
  ceiling the column allows, shrunk to the room when the room is still at or above the
  legibility floor, or **deferred** to the next page (`pagination.picture-deferred`) with
  the text taking the room it left. It is never cropped, never dropped in silence, and
  never printed shorter than its floor;
* a text block taller than the content box alone is placed alone on its own page with the
  overflow **recorded** (`pagination.block-overflows`): refusing is allowed, silence is not.

Every decision carries a `Reason` so the break is auditable, and the caller re-measures
after placing (`report.py` runs the loop); this module never assumes its estimate was right.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Final

from app.composition.intent.geometry import MIN_END_LINES, PageBox
from app.composition.intent.terms import Finding, Reason

# A widow rule only applies near the foot of a full page. Applied to every page it turns
# a run of short paragraphs into one paragraph per page, which is a worse page, not a
# better one: the page must be at least this full before a short last block is pushed.
WIDOW_FILL_SHARE: Final[float] = 0.6

#: A page must earn its sheet: a segment that cannot fill this share of the content box is
#: folded into the page before it, grouped with its kind, held, or omitted. A sheet that holds
#: one line is not a page, it is a gap in the paper.
MIN_PAGE_SHARE: Final[float] = 0.22

# A page must give the reader somewhere to start: the front page carries at least this
# many lines of body text, and the last page of the edition is not left with one line.

# A paragraph may be continued across a page break, but only as a **recorded** move: at a line
# boundary, with at least this many lines on each side, and never in silence. A page that ends on
# one line of a paragraph, or opens on one, is a widow and an orphan at once — which is the whole
# reason the paragraph was atomic before the owner allowed a continuation. Two is the floor the
# owner set; below it the paragraph moves whole instead.
SPLIT_MIN_LINES: Final[int] = 2
# A paragraph short enough to read as one object is never split, however much room is left: the
# owner's call (2/2 of a four-line paragraph reads as a mistake, not a page break), and it is also
# what keeps the record rare enough to mean something.
SPLIT_MIN_PARAGRAPH_LINES: Final[int] = 5
#: A picture on the front page leaves room for the rows that follow it. Block heights are
#: rounded to 0.1px and a browser rounds a line up, so a reserve that is exactly the following
#: rows' height can still fail to place them: `long-read`'s phone front reserved 327.8px for a
#: plate and a paragraph that needed 327.8px, and the paragraph went to page 2 by 0.0000001px.
#: The slack is the rounding, stated once, and it is smaller than one line of type.
FRONT_START_SLACK_PX: Final[float] = 6.0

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
    # A picture's height at the full column width, aspect preserved (`content_w * h / w`),
    # from the browser's measurement of the asset, and its width/height ratio. None when no
    # shape is known: the box then comes from the last measured height, and says so.
    picture_px: float | None = None
    aspect: float | None = None
    # A display repeat ("pull_quote", "figure") is a block the page must hold, not furniture.
    # It carries the source block it repeats and costs its own height.
    device: str | None = None
    # A section mark that introduces the next piece: it must not end a page, or the reader gets
    # a heading with nothing under it. It moves down with the material it introduces, and when
    # it cannot move any further the state is named (`page.orphan-opener`).
    keep_with_next: bool = False
    # This item is the *second* half of a paragraph the paginator continued: the page it opens
    # takes it without a first-line indent and without the widow rule, and both halves keep the
    # same block id so the ledger can join them back into one block.
    continued: bool = False


def _picture_px(item: Item) -> float:
    """The largest height this picture can print at: the column width, aspect preserved."""
    return item.picture_px if item.picture_px is not None else item.height


@dataclass(frozen=True)
class Fitted:
    """One page: the blocks it holds, the height it uses, and why it stops there.

    `pictures` is the declared box of every picture on the page — (block, height, width) —
    whether or not it was reduced. The plan reads it, so the box the renderer is told to
    draw and the box the paginator measured are one number, not two.
    """

    number: int
    blocks: tuple[int, ...]
    used_px: float
    overflow_px: float
    reason: Reason
    shrunk: tuple[tuple[int, float, float], ...] = ()
    pictures: tuple[tuple[int, float, float], ...] = ()
    # The display repeats this page carries, with the height each costs it. They are not in
    # `blocks`: a repeat has no source occurrence of its own, and the ledger counts blocks
    # once. The height travels with the name so a page re-measured after a split still knows
    # what it spends on the repeat.
    repeats: tuple[tuple[str, float], ...] = ()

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
            "pictures": [
                [block, round(height, 1), round(width, 1)] for block, height, width in self.pictures
            ],
            "repeats": [[name, round(height, 1)] for name, height in self.repeats],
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


def stub_kind(kind: str, text: str | None) -> str:
    """Which stub this block is — "disclosure", "label" — or "" when it gives a reader a start.
    One home for the rule: `is_stub` asks this, the front page's reserve asks this, and the
    record that names a stolen start writes the answer.
    """
    body = (text or "").strip()
    if kind not in ("paragraph", "heading") or len(body) > STUB_MAX_CHARS:
        return ""
    if STUB_PATTERN.search(body):
        return "disclosure"
    return "label" if len(body.split()) <= 3 else ""


def is_stub(kind: str, text: str | None) -> bool:
    """A disclosure, a credit, or a numeral: lines without a start."""
    return bool(stub_kind(kind, text))


def _text_lines(blocks: Sequence[int], items: Mapping[int, Item], box: PageBox) -> int:
    return sum(_lines_of(items[block], box) for block in blocks if items[block].kind != "image")


def front_start_cost(rest: Sequence[Item], box: PageBox) -> float:
    """What a front picture must leave behind it: the notes, and the first real paragraph.

    The front page owes the reader a start. The old reserve was a fixed eight lines, and any
    row that followed the plate could spend it: on `long-read`'s phone front the plate took
    237px, two stubs took the reserved room, and the story's first paragraph was pushed to
    page 2, so the front held 0 readable lines on 311 of 493px. The room a picture must leave
    is the room the rows *after it* actually need, up to and including the first block that
    gives the reader a start.

    A run of notes with nothing substantive behind it reserves only the notes: the picture is
    then the page's content, and `pagination.front-short` names the missing start with numbers.
    """
    cost = 0.0
    for row in rest:
        if row.kind in ("image", "device"):
            break
        cost += row.height
        # A block whose text was not recorded cannot be *shown* to be a stub, so it is not
        # assumed to be one: the reserve errs towards the reader's start.
        if row.text is None or not stub_kind(row.kind, row.text):
            return cost
    return cost


def _owner_kind(owner: Mapping[int, Any], block: int) -> str:
    """The kind of the story a block belongs to. `owner` may carry a record or a tuple."""
    row = owner.get(block)
    if row is None:
        return ""
    if isinstance(row, tuple):
        return str(row[1]) if len(row) > 1 else ""
    return str(getattr(row, "kind", ""))


def _thin(page: Fitted, kinds: set[str], share: float, why: str) -> Finding:
    """A thin page that cannot fold keeps its sheet, and its record carries its own numbers."""
    counted = {"blocks": list(page.blocks), "kinds": sorted(kinds), "px": round(page.used_px, 1)}
    stated = {"page": page.number, "share": round(share, 3), "why": why}
    return Finding("page.thin", {**counted, **stated})


def earn_pages(
    fit: PageFit,
    *,
    owner: Mapping[int, Any],
    box: PageBox,
    kinds_that_may_be_held: frozenset[str] = frozenset({"closing", "sponsor", "other"}),
) -> PageFit:
    """A boundary does not automatically earn a sheet.

    Each page whose content is thinner than `MIN_PAGE_SHARE` of its capacity is folded into the
    page before it when it fits (`page.folded`). The edition's **last** page folds whatever piece
    it belongs to: the paper is ending, so no break a reader is using moves. A page mid-story
    keeps its sheet. A thin page that cannot fold keeps its sheet too and says so with its
    numbers (`page.thin`); furniture with no page of its own kind to join is held
    (`segment.held`), which the caller records as an exclusion. A page that prints nothing is not
    a page (`page.empty`). No page is ever silently dropped.
    """
    findings: list[Finding] = list(fit.findings)
    # A page with no block prints nothing: a folio with no paper under it (Q29). It goes, and it
    # says so, because the folio counts what printed.
    findings.extend(
        Finding("page.empty", {"page": page.number, "why": "no block, so it prints nothing"})
        for page in fit.pages
        if not page.blocks
    )
    pages: list[Fitted] = [page for page in fit.pages if page.blocks]
    if not pages:
        return PageFit((), tuple(findings))
    rebuilt: list[Fitted] = [pages[0]]
    for index, page in enumerate(pages[1:], start=2):
        capacity = box.capacity(page.number)
        share = page.used_px / capacity if capacity else 1.0
        if share >= MIN_PAGE_SHARE:
            rebuilt.append(page)
            continue
        previous = rebuilt[-1]
        kinds = {_owner_kind(owner, block) for block in page.blocks}
        kind = _owner_kind(owner, previous.blocks[0])
        # A fold may not make one page straddle two pieces of material: that is worse than a
        # thin page. Same kind only (furniture may join its own kind, never the story) — except
        # on the last page, where nothing follows it and no break a reader is using can move.
        same_piece = kinds == {kind} or (kinds <= kinds_that_may_be_held and kind in kinds)
        last = index == len(pages)
        if not same_piece and not last:
            # It cannot fold without straddling two pieces: the sheet stays, and it says why.
            findings.append(_thin(page, kinds, share, "not foldable without straddling"))
            rebuilt.append(page)
            continue
        if previous.used_px + page.used_px <= box.capacity(previous.number):
            # The page folds into the one before it: its number becomes that page's.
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
            rebuilt[-1] = replace(
                previous,
                blocks=previous.blocks + page.blocks,
                used_px=previous.used_px + page.used_px,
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
                pictures=previous.pictures + page.pictures,
                repeats=previous.repeats + page.repeats,
            )
            continue
        if same_piece and kinds <= kinds_that_may_be_held:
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
        # It would fold and the page before it has no room: the sheet stays and says so.
        findings.append(_thin(page, kinds, share, "it does not fit into the page before it"))
        rebuilt.append(page)
    # A page's new number is its place in the rebuilt set; a removed page keeps the number its
    # record names. One map, applied to every finding that names a page, so a record and the
    # artifact speak the same numbers: `image-heavy` phone once recorded a continuation 16 -> 17
    # that printed on 18 -> 19, and the plan could not find the paragraph on either page.
    renumber: dict[int, int] = {page.number: index + 1 for index, page in enumerate(rebuilt)}
    # Renumber after folding or holding.
    numbered = [
        Fitted(
            number=index + 1,
            blocks=page.blocks,
            used_px=page.used_px,
            overflow_px=page.overflow_px,
            reason=page.reason,
            shrunk=page.shrunk,
            pictures=page.pictures,
            repeats=page.repeats,
        )
        for index, page in enumerate(rebuilt)
    ]
    return PageFit(tuple(numbered), _renumbered(findings, renumber))


#: The records whose `page` names a page that no longer exists: a fold or a hold removed it. Their
#: `page` keeps the number it had — that is what it is a record of — and `into` says where the
#: material went. Renaming `page` would make the record claim a page prints what it does not hold.
REMOVED_PAGE_CODES: Final[frozenset[str]] = frozenset({"page.folded", "page.empty", "segment.held"})

#: The records whose two pages are the two pages their block prints on. They are resolved against
#: the finished artifact (`relocated`), not shifted with a page: a boundary split can move one half
#: of a paragraph without the other, and a shifted number then names a page the block is not on.
RELOCATED_CODES: Final[frozenset[str]] = frozenset({"paragraph.continued"})


def relocated(findings: Sequence[Finding], pages: Sequence[Fitted]) -> tuple[Finding, ...]:
    """A continuation's two pages are the pages its block prints on.

    The paginator writes the pair before a boundary split or a fold renumbers the pages, and a
    split can separate the halves: `image-heavy` A4 straddled a story boundary on page 8, the
    paragraph's first half moved to 9, and the record still said 8 -> 11. So the pair is resolved
    against the finished pages at the end: the first page holding the block and the last one. Two,
    by construction; a record that cannot be resolved is left as the paginator wrote it and the
    check refuses it (`page.continuation-missing`).
    """
    where: dict[int, list[int]] = {}
    for page in pages:
        for block in page.blocks:
            where.setdefault(block, []).append(page.number)
    rows: list[Finding] = []
    for finding in findings:
        block = finding.params.get("block")
        if finding.code not in RELOCATED_CODES or not isinstance(block, int):
            rows.append(finding)
            continue
        printed = sorted(set(where.get(block, ())))
        if len(printed) != 2:
            rows.append(finding)
            continue
        rows.append(
            Finding(
                finding.code,
                {**finding.params, "from_page": printed[0], "to_page": printed[1]},
            )
        )
    return tuple(rows)


def _renumbered(findings: Sequence[Finding], renumber: Mapping[int, int]) -> tuple[Finding, ...]:
    """Findings that name a page, renamed to the page the fold left it as.

    A record's `page`, `from_page` and `to_page` are the numbers the artifact prints; anything
    else is a record that cannot be resolved against the plan. `into` is renamed too, because it
    names the page a folded page became.
    """
    rows: list[Finding] = []
    for finding in findings:
        params = dict(finding.params)
        renamed = False
        keys = ("from_page", "to_page", "into")
        if finding.code not in REMOVED_PAGE_CODES:
            keys = (*keys, "page")
        if finding.code in RELOCATED_CODES:
            # Its pages are resolved against the block's own appearances (`relocated`), not
            # shifted with a page number: one home for a pair that must agree with the artifact.
            keys = ("into",)
        for key in keys:
            value = params.get(key)
            if isinstance(value, int) and renumber.get(value, value) != value:
                params[key] = renumber[value]
                renamed = True
        rows.append(Finding(finding.code, params) if renamed else finding)
    return tuple(rows)


def paginate(items: Sequence[Item], box: PageBox, *, max_pages: int = MAX_PAGES) -> PageFit:
    """Greedy capacity fill with the boundary rules above. Deterministic, and it advances.

    Progress guarantee: every iteration consumes at least one item or stops with a finding.
    An empty page is never emitted, so a rule that cannot be satisfied cannot loop.
    """
    findings: list[Finding] = []
    pages: list[Fitted] = []
    remaining = list(items)
    by_block = {item.block: item for item in items}

    # Pictures that did not fit at or above their floor on the page they arrived at. They
    # print on the next page, behind the paragraph it continues if there is one, so a picture is
    # never dropped and never printed as a slit. The record names both pages.
    deferred: list[Item] = []

    while remaining or deferred:
        if len(pages) >= max_pages:
            findings.append(
                Finding(
                    "pagination.budget-exhausted",
                    {"max_pages": max_pages, "unplaced": len(remaining) + len(deferred)},
                )
            )
            break

        page_number = len(pages) + 1
        capacity = box.capacity(page_number)
        blocks: list[int] = []
        pictures: list[tuple[int, float, float]] = []
        repeats: list[tuple[str, float]] = []
        used = 0.0
        shrunk: list[tuple[int, float, float]] = []
        reason: Reason | None = None

        # A deferred picture leads the page it moved to: that is what "defers to the next
        # page" means, and a page that starts with a picture is the shape the owner asked for.
        # One thing outranks that: the second half of a continued paragraph must print next to
        # its first half, so where this page opens on a paragraph's tail the tail prints first
        # and the picture follows it. Nothing prints between the halves; the picture pays, and
        # may travel one page further if it does not fit behind the tail.
        if deferred:
            waiting = len(deferred)
            remaining = deferred + remaining
            if len(remaining) > waiting and remaining[waiting].continued:
                tail = remaining.pop(waiting)
                remaining.insert(0, tail)
            deferred = []

        while remaining:
            item = remaining[0]
            height = item.height
            room = capacity - used

            if item.kind == "image":
                # The one home for the rule: geometry.PageBox.picture_box. The front page owes
                # the reader a start, so a front-page picture leaves room for the rows that
                # follow it and for the paragraph that starts the story. If it cannot print at
                # or above its floor beside that paragraph, it defers and the text takes the
                # room; the record names both pages.
                room_for_picture = room
                reserved = 0.0
                if page_number == 1 and remaining[1:]:
                    # The reader's start: the rows the picture must leave room for, and never
                    # less than the front page's target of eight lines.
                    reserved = max(
                        front_start_cost(remaining[1:], box) + FRONT_START_SLACK_PX,
                        MIN_FRONT_LINES * box.line_px + 4 * box.para_gap,
                    )
                    if 0 < reserved <= room:
                        room_for_picture = room - reserved
                floor = min(box.picture_floor_px, min(_picture_px(item), box.picture_max_px))
                if reserved and room_for_picture < floor:
                    deferred.append(item)
                    remaining.pop(0)
                    findings.append(
                        Finding(
                            "pagination.picture-deferred",
                            {
                                "kind": item.kind,
                                "block": item.block,
                                "from_page": page_number,
                                "to_page": page_number + 1,
                                "needed_px": round(_picture_px(item), 1),
                                # The room the picture was offered, the room the reader's start
                                # needed, and the free room the page had: three numbers, so the
                                # decision can be checked without re-deriving it.
                                "room_px": round(max(0.0, room_for_picture), 1),
                                "free_px": round(max(0.0, room), 1),
                                "reserved_px": round(reserved, 1),
                                "floor_px": round(box.picture_floor_px, 1),
                                "why": "the front cannot hold the picture and a paragraph that "
                                "gives the reader a start",
                            },
                        )
                    )
                    continue
                placed = box.picture_box(_picture_px(item), room_for_picture)
                if placed.defers and blocks:
                    deferred.append(item)
                    remaining.pop(0)
                    findings.append(
                        Finding(
                            "pagination.picture-deferred",
                            {
                                "kind": item.kind,
                                "block": item.block,
                                "from_page": page_number,
                                "to_page": page_number + 1,
                                "needed_px": round(_picture_px(item), 1),
                                # The room the picture was offered. On the front page that is
                                # less than the page's free room, because the reader's start is
                                # reserved first; `reserved_px` says how much.
                                "room_px": round(max(0.0, room_for_picture), 1),
                                "free_px": round(max(0.0, room), 1),
                                "reserved_px": round(reserved, 1),
                                "floor_px": round(box.picture_floor_px, 1),
                                "why": "the picture does not print at or above its floor in the "
                                "room this page has left, so it prints whole on the next page",
                            },
                        )
                    )
                    if reserved:
                        # The front page withheld room for the reader's start; the text keeps
                        # it and the plate waits. This is the recorded move that lets a picture
                        # print behind blocks that follow it.
                        continue
                    # Any other page ends at the gap: the picture leads the next page, and
                    # nothing that follows it in the source may print behind it (`long-read`
                    # A4 printed block 35, the next story's title, above block 24, the divider
                    # that comes first). The room left on this page is not spent.
                    reason = Reason(
                        "break",
                        "break.picture-deferred",
                        {
                            "block": item.block,
                            "needed_px": round(_picture_px(item), 1),
                            "room_px": round(max(0.0, room_for_picture), 1),
                        },
                    )
                    break
                if placed.defers:
                    # An empty page cannot be given less room by moving the picture on: it
                    # would loop. Place it at the ceiling and say the page is overspent.
                    placed = box.picture_box(_picture_px(item), capacity)
                height = placed.height_px if placed.height_px is not None else capacity
                # The box the renderer will draw, stated once: height from the rule, width
                # from the aspect the browser measured.
                pictures.append((item.block, height, height * (item.aspect or 1.0)))
                if placed.code == "picture.short-at-full-width":
                    findings.append(
                        Finding(
                            "pagination.picture-below-floor",
                            {
                                "block": item.block,
                                "page": page_number,
                                "picture_px": round(height, 1),
                                "floor_px": round(box.picture_floor_px, 1),
                                "why": "shorter than the floor at the full column width, and "
                                "it cannot be raised without cropping",
                            },
                        )
                    )
                elif placed.code == "picture.shrunk-to-room":
                    factor = height / _picture_px(item) if _picture_px(item) else 1.0
                    shrunk.append((item.block, round(factor, 4), round(height, 1)))
                    findings.append(
                        Finding(
                            "pagination.picture-shrunk",
                            {
                                "block": item.block,
                                "page": page_number,
                                "px": round(height, 1),
                                "factor": round(factor, 4),
                                "floor_px": round(box.picture_floor_px, 1),
                            },
                        )
                    )

            if item.kind == "device":
                # A repeat prints with its block or not at all: it may never open a page (a
                # sentence repeated from the previous sheet) and it may never push the page
                # over its box. Withheld is a recorded outcome; overflowing is not.
                if height > room or not blocks:
                    findings.append(
                        Finding(
                            "device.withheld-for-space",
                            {
                                "device": item.device,
                                "page": page_number,
                                "block": item.block,
                                "needed_px": round(height, 1),
                                "room_px": round(max(0.0, room), 1),
                                "why": "the repeat does not fit beside its own block",
                            },
                        )
                    )
                    remaining.pop(0)
                    continue
                repeats.append((item.device or "device", height))
                used += height
                remaining.pop(0)
                continue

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
                # A paragraph that does not fit may *continue* across the break: the lines that
                # fit print here, the rest opens the next page, at a line boundary and at a word
                # boundary inside it (the renderer cuts where this record says). The move is
                # recorded, so the ledger can join the halves and the check can refuse a two-page
                # block that no record names. It never moves material earlier (Q7), and a
                # paragraph taller than a whole page is not sliced: it prints alone and is named
                # (`pagination.block-overflows`).
                if item.kind == "paragraph" and blocks and height <= capacity:
                    lines = _lines_of(item, box)
                    keep = int(room // box.line_px)
                    if (
                        lines >= SPLIT_MIN_PARAGRAPH_LINES
                        and SPLIT_MIN_LINES <= keep <= lines - SPLIT_MIN_LINES
                    ):
                        blocks.append(item.block)
                        used += keep * box.line_px
                        remaining[0] = replace(
                            item,
                            height=item.height - keep * box.line_px,
                            lines=lines - keep,
                            continued=True,
                        )
                        findings.append(
                            Finding(
                                "paragraph.continued",
                                {
                                    "block": item.block,
                                    "from_page": page_number,
                                    "to_page": page_number + 1,
                                    "lines_before": keep,
                                    "lines_after": lines - keep,
                                    # The one number the renderer cuts at: lines from the start of
                                    # the paragraph. Both halves carry it, so each knows where the
                                    # other stops without having drawn first.
                                    "split_after_lines": keep,
                                    "height_px": round(keep * box.line_px, 1),
                                },
                            )
                        )
                        reason = Reason(
                            "break",
                            "break.paragraph-continued",
                            {"block": item.block, "lines_here": keep, "lines_next": lines - keep},
                        )
                        break
                reason = Reason(
                    "break",
                    "break.capacity",
                    {"next": item.block, "needed_px": round(height, 1), "room_px": round(room, 1)},
                )
                break

            # An opener keeps with the material it introduces: a mark with nothing under it
            # reads as a mistake (`long-read` p6 ended on the one word "Following").
            if item.keep_with_next and len(remaining) > 1:
                lookahead = remaining[1].height
                if lookahead > room - height:
                    params = {
                        "block": item.block,
                        "next": remaining[1].block,
                        "needed_px": round(lookahead, 1),
                        "room_px": round(max(0.0, room - height), 1),
                    }
                    if blocks:
                        reason = Reason("break", "break.orphan-opener", params)
                        break
                    # Already at the top of this page: moving it again would emit an empty
                    # page. It stays, and the state is named rather than left to the reader.
                    findings.append(Finding("page.orphan-opener", {"page": page_number, **params}))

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
                pictures=tuple(pictures),
                repeats=tuple(repeats),
            )
        )

    # The front page owes the reader a start; if the material cannot give it, say so.
    if pages and pages[0].blocks:
        front_lines = _text_lines(pages[0].blocks, by_block, box)
        stubs = [
            {
                "block": block,
                "chars": len(str(by_block[block].text or "")),
                "why": stub_kind(by_block[block].kind, by_block[block].text),
            }
            for block in pages[0].blocks
            if stub_kind(by_block[block].kind, by_block[block].text)
        ]
        readable = sum(
            _lines_of(by_block[block], box)
            for block in pages[0].blocks
            if by_block[block].kind != "image"
            and not stub_kind(by_block[block].kind, by_block[block].text)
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
    findings: Sequence[Finding] = (),
) -> PageFit:
    """A page holds one piece of material: a boundary inside a page starts a new page.

    `owner` maps a block to the story it belongs to: `(story key, kind, title)`. A page whose
    blocks belong to one owner keeps its own break reason. A page that straddles a
    boundary is cut at the boundary: the second piece moves to a page of its own with
    `break.segment-start` naming the material, so a page cannot print one story under
    another story's head.

    Cutting a page only ever shortens it, so a split cannot push a page over its box.
    Numbers are reassigned in reading order, and each page's use and capacity follow
    its new position (the front page has less room than a continuation). A finding that names a
    page is renamed with it: a record written before a split that named page 15 must name the
    page 15 became, or it cannot be resolved against the plan.
    """
    limits = {block: height for page in pages for block, height, _width in page.pictures}
    # A page that holds one piece of a continued paragraph holds that piece, not the whole block.
    # Recomputing the page's use from the whole height made `long-read`'s phone page 3 claim 818.2
    # of a 592.9 box while it printed 575.4: the numbers a reader never sees were wrong, and every
    # page holding a piece was recorded as an overflow.
    continuations = {
        int(row.params["block"]): int(row.params.get("split_after_lines") or 0)
        for row in findings
        if row.code == "paragraph.continued" and "block" in row.params
    }
    seen: set[int] = set()

    def height_of(block: int) -> float:
        whole = limits.get(block, heights[block])
        if block not in continuations:
            return whole
        before = continuations[block] * box.line_px
        return before if block not in seen else whole - before

    # blocks, why the page ends, the reductions, every placed picture, and every repeat.
    Row = tuple[
        tuple[int, ...],
        Reason,
        tuple[tuple[int, float, float], ...],
        tuple[tuple[int, float, float], ...],
        tuple[tuple[str, float], ...],
    ]
    rows: list[Row] = []
    renumber: dict[int, int] = {}
    for page in pages:
        # A page keeps its number if it is not split; if it is, the first piece keeps it and the
        # rest move on, so a record about the page names the piece that begins on it.
        renumber[page.number] = len(rows) + 1
        groups = _groups(page.blocks, owner)
        if len(groups) == 1:
            rows.append((page.blocks, page.reason, page.shrunk, page.pictures, page.repeats))
            continue
        for position, group in enumerate(groups):
            kept_blocks = set(group)
            blocks = tuple(group)
            kept = tuple(row for row in page.shrunk if row[0] in kept_blocks)
            pictures = tuple(row for row in page.pictures if row[0] in kept_blocks)
            if position == 0:
                rows.append((blocks, page.reason, kept, pictures, page.repeats))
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
                    pictures,
                    page.repeats,
                )
            )

    out: list[Fitted] = []
    for number, (blocks, reason, shrunk, pictures, repeats) in enumerate(rows, start=1):
        # What the page holds: its blocks, and the repeats it made room for.
        used = sum(height_of(block) for block in blocks) + sum(px for _name, px in repeats)
        seen.update(blocks)
        out.append(
            Fitted(
                number=number,
                blocks=blocks,
                used_px=used,
                overflow_px=max(0.0, used - box.capacity(number)),
                reason=reason,
                shrunk=shrunk,
                pictures=pictures,
                repeats=repeats,
            )
        )
    return PageFit(tuple(out), _renumbered(findings, renumber))
