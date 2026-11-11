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

from app.composition.intent import furniture
from app.composition.intent.furniture import role_for
from app.composition.intent.geometry import MIN_END_LINES, PageBox
from app.composition.intent.page_records import (
    charge,
    merged_repeats_from,
    records_for,
)
from app.composition.intent.terms import Finding, Reason

# A widow rule only applies near the foot of a full page. Applied to every page it turns
# a run of short paragraphs into one paragraph per page, which is a worse page, not a
# better one: the page must be at least this full before a short last block is pushed.
WIDOW_FILL_SHARE: Final[float] = 0.6

#: A rendered page may be this much taller than its box and still be the same page: the page's
#: height is a *minimum*, so a page that fits reports the box itself, and the browser's last
#: fraction of a pixel is rounding. `report.page_box_findings` reads the same number for the same
#: reason, and the fold pass asks that one question rather than inventing a second tolerance.
PAGE_FIT_TOLERANCE_PX: Final[float] = 2.0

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
#: The shortest paragraph a page break may split, in **the lines the paginator counts**: a drawn
#: column's. Seven column lines is 295 characters, which is 4.8 lines at the 62-character measure a
#: wide body draws and 7 in a 42.2-character column: a paragraph that reads as four lines at either
#: measure is 5.9 column lines at most, so seven keeps it out of a break. The floor was authored as
#: "four box lines" when the box counted 73 characters a line and the column 42.2 (6.9 column
#: lines); the drawn 15px body moved the box's own count to 87.7, and the widest measure a stance
#: *draws* is the 62-character one, so the number stands and the derivation is this one
#: (TASK-DK0326). A paragraph's lines re-base with the measure; this floor is about text length.
SPLIT_MIN_PARAGRAPH_LINES: Final[int] = 7
#: A picture on the front page leaves room for the rows that follow it. Block heights are
#: rounded to 0.1px and a browser rounds a line up, so a reserve that is exactly the following
#: rows' height can still fail to place them: `long-read`'s phone front reserved 327.8px for a
#: plate and a paragraph that needed 327.8px, and the paragraph went to page 2 by 0.0000001px.
#: The slack is the rounding, stated once, and it is smaller than one line of type.
FRONT_START_SLACK_PX: Final[float] = 6.0

#: A **furniture floor measured against the box**, not a paragraph's length: what a front page owes
#: the reader by way of a start. Converting it to column lines would be a policy change (it would
#: demand 14), not arithmetic — TASK-DK0321 review.
MIN_FRONT_LINES: Final[int] = 8

#: Segment kinds that never start a piece of their own. A picture and a closing run belong with the
#: material the page already holds: their own story key is an accident of classification, and a
#: piece of its own is a sheet the reader pays for and cannot fill (TASK-DK0285, TASK-DK0286).
JOINING_KINDS: Final[frozenset[str]] = frozenset({"closing"})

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
#: A **furniture floor measured against the box** (how little a last page may carry and still be a
#: page), not a paragraph's length: it does not re-base with the column.
MIN_LAST_LINES: Final[int] = 2

# A step budget is a guard against a defect, not a plan; if it trips, the caller hears it.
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
    # The block each repeat repeats, one entry per `repeats` entry and in the same order: a
    # repeat belongs to the page holding the material it repeats, so a boundary split has to
    # know which group keeps it. Empty means **unstated** — a page built by hand, or rebuilt
    # from a plan that prints a repeat without its source — never "every page holds it".
    # Not serialized (`as_dict`): the plan and the manifest state a repeat's name and cost, and
    # the association is the paginator's own reason for where it prints.
    repeats_from: tuple[int, ...] = ()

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


def drawn_chars(box: PageBox) -> float:
    """How many characters a **drawn column** holds: the measure the DOM actually lays out.

    One author for the number three places were computing differently (TASK-DK0317, DK0320,
    DK0326). A reading page draws two columns of 316.82px, and 42.2 characters is what fits a line
    there at the drawn 15px body — the same 42.2 `furniture.page_grid` states for the page, because
    this asks that grid rather than dividing the width again. The second division was a second
    author: it read the box's `font_px` (18, a size the page never drew) and reported 35.2, so a
    655 character paragraph cost 19 lines where the page drew 15. Estimating at 73 characters (the
    box's whole measure) made every block a third shorter than the paper draws it, and the capacity
    multiplier was a second correction over that mistake.
    """
    return max(1.0, furniture.page_grid(box, furniture.READING, 2).characters)


def estimate_height(kind: str, text: str | None, box: PageBox, *, rows: int = 0) -> float:
    """A deterministic first estimate, in the heights a drawn column takes."""
    if kind == "image":
        return box.content_h * 0.4
    if kind == "list":
        # Every item takes a line at least, and the block's own words wrap: a constant two lines
        # an item charged `image-heavy`'s phone page 7 six lines where the page drew eighteen
        # (135px against 414, the +279 that made the page 1.21x its box; TASK-DK0338).
        lines = max(rows, math.ceil(len(text or "") / drawn_chars(box)))
        return lines * box.line_px + box.para_gap
    chars = len(text or "")
    lines = max(1, math.ceil(chars / drawn_chars(box)))
    if kind == "heading":
        return lines * box.font_px * 1.2 + box.para_gap
    return lines * box.line_px + box.para_gap


def _lines_of(item: Item, box: PageBox) -> int:
    """The lines this block takes a drawn column — never fewer than the count it states.

    **The conservation guard** (TASK-DK0321 review): the larger of what the item states and what
    its own text wraps to at the drawn column, so a re-measure can only *tighten* a rule, never
    loosen one by counting the same paragraph differently. That is the layer that catches the class
    the Q10 re-base was an instance of.
    """
    stated = item.lines or max(1, round(item.height / box.line_px))
    if item.text is None or item.kind not in ("paragraph", "heading", "quote"):
        return stated
    return max(stated, math.ceil(len(item.text) / drawn_chars(box)))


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


def _rows_by_block(items: Sequence[Item]) -> dict[int, Item]:
    """The row that *is* each source block: one block, one row, and never a device row.

    A device is a second row carrying the **source block's id** (`_with_devices` appends
    `Item(source_block, "device", ...)`), so a plain `{item.block: item}` map lost the race: for a
    paragraph that carries a pull quote it answered with the quote. `by_block[block].height` was
    then the quote's height and `_text_lines` counted the paragraph as one line, which fed the
    balance predicate, `pagination.short-page`, `pagination.front-short` and every line check
    (TASK-DK0282). A device owns no block, so it is not a candidate answer here.
    """
    return {item.block: item for item in items if item.kind != "device"}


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


def _deferred(
    item: Item, page: int, box: PageBox, *, room: float, free: float, reserved: float, why: str
) -> Finding:
    """The one record for a picture that prints whole on the next page instead.

    Three numbers travel with it — the room it was offered, the room the page had free, and the
    room the reader's start reserved — so the decision can be checked without re-deriving it.
    """
    return Finding(
        "pagination.picture-deferred",
        {
            "kind": item.kind,
            "block": item.block,
            "from_page": page,
            "to_page": page + 1,
            "needed_px": round(_picture_px(item), 1),
            "room_px": round(max(0.0, room), 1),
            "free_px": round(max(0.0, free), 1),
            "reserved_px": round(reserved, 1),
            "floor_px": round(box.picture_floor_px, 1),
            "why": why,
        },
    )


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
    against the finished pages at the end: the first page holding the block and the last one.

    **Three cases, and each says what happened.** Two pages: the pair is those two. **One page: the
    halves were re-joined** — a boundary cut or a fold moved the first half onto the page the second
    already had — so there is no continuation to state and the record is withdrawn rather than left
    naming a page that does not hold the block (TASK-DK0317; the banker's new cuts made this case
    routine, and `long-read` A4 block 12 kept a record for a paragraph that had stopped continuing).
    More than two: left as written, and the check refuses it (`page.continuation-missing`), because
    a block cannot print in three pieces.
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
        if len(printed) < 2:
            continue
        if len(printed) > 2:
            rows.append(finding)
            continue
        rows.append(
            Finding(
                finding.code,
                {**finding.params, "from_page": printed[0], "to_page": printed[1]},
            )
        )
    return tuple(rows)


def renumbered(findings: Sequence[Finding], renumber: Mapping[int, int]) -> tuple[Finding, ...]:
    """Findings that name a page, renamed to the page the fold left it as.

    A record's `page`, `from_page` and `to_page` are the numbers the artifact prints; anything else
    is a record that cannot be resolved against the plan. `into` is renamed too, because it names
    the page a folded page became. A continuation is left to `relocated`: its pair is the pages its
    block prints on, not numbers shifted with a page.
    """
    rows: list[Finding] = []
    for finding in findings:
        params = dict(finding.params)
        if finding.code in RELOCATED_CODES:
            keys: tuple[str, ...] = ("into",)
        elif finding.code in REMOVED_PAGE_CODES:
            keys = ("from_page", "to_page", "into")
        else:
            keys = ("from_page", "to_page", "into", "page")
        moved = {key: params[key] for key in keys if isinstance(params.get(key), int)}
        renamed = {key: renumber[value] for key, value in moved.items() if value in renumber}
        rows.append(Finding(finding.code, {**params, **renamed}) if renamed else finding)
    return tuple(rows)


def _carried_devices(withheld: Sequence[Item], kept: Sequence[int], room: float) -> list[Item]:
    """The repeats a rebuild may print beside the block the move brought to this page.

    A repeat that a page had no room for is not that page's last word. The balance move below
    empties a page and prints its last block on the page after it; when that block is the one a
    repeat names, the repeat has never had a page with room for it, and a page that is rebuilt is
    rebuilt whole (TASK-DK0280). It travels with its block, and it is placed only if it fits: a
    repeat still costs its own height on the page that receives it (TASK-DK0337).
    """
    carried: list[Item] = []
    for item in withheld:
        if item.block not in kept or item.height > room:
            continue
        carried.append(item)
        room -= item.height
    return carried


def paginate(
    items: Sequence[Item],
    box: PageBox,
    *,
    max_pages: int = MAX_PAGES,
    roles: Sequence[str] = (),
    owner: Mapping[int, tuple[str, str, str | None]] | None = None,
    offset: int = 0,
) -> PageFit:
    """Greedy capacity fill with the boundary rules above. Deterministic, and it advances.

    Progress guarantee: every iteration consumes at least one item or stops with a finding.
    An empty page is never emitted, so a rule that cannot be satisfied cannot loop.

    `roles` is the sequence's schedule, in page order: a page is cut against the capacity its
    *role* leaves, so a feature page holds fewer rows than a reading page before a single row is
    placed. With no schedule every page falls back to `role_for`'s front/reading rule, which is
    the paper this paginator printed before a sequence existed.

    `owner` maps a block to the story it belongs to: `(story key, kind, title)`, narrowed from
    a map keyed `(item, block)` by `owner_rows`. With it, a page holds one piece of material —
    a block from another story starts a new page *as it is placed*, so a full page stays full
    and the rows after the boundary keep filling it; the same boundary applied as a cut
    afterwards leaves each piece alone on its page, which is air the reader paid a sheet for
    (TASK-DK0285). `split_at_boundaries` keeps the cut for material that straddles.
    """
    findings: list[Finding] = []
    pages: list[Fitted] = []
    remaining = list(items)
    by_block = _rows_by_block(items)

    # Pictures that did not fit at or above their floor on the page they arrived at. They
    # print on the next page, behind the paragraph it continues if there is one, so a picture is
    # never dropped and never printed as a slit. The record names both pages.
    deferred: list[Item] = []
    # Repeats a page had no room for beside their own block. They are not spent: a page rebuilt
    # below may print the block on a page with room, and the repeat goes with it (TASK-DK0337).
    withheld: list[Item] = []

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
        # The page this prints as, in the edition: a story placed after another is cut against the
        # pages it will occupy, never against a numbering that starts at one for it. A turn page
        # holds less than a dense one, and cutting for the wrong one overfills it (TASK-DK0317).
        printed_as = offset + page_number
        capacity = furniture.room(box, printed_as, roles)
        blocks: list[int] = []
        pictures: list[tuple[int, float, float]] = []
        repeats: list[tuple[str, float]] = []
        # The block each of those repeats repeats, in the same order. It is read by
        # `split_at_boundaries`: a repeat belongs to the page that holds its source block.
        repeats_from: list[int] = []
        used = 0.0
        shrunk: list[tuple[int, float, float]] = []
        reason: Reason | None = None

        # A deferred picture leads the page it moved to: that is what "defers to the next
        # page" means, and a page that starts with a picture is the shape the owner asked for.
        # One thing outranks that: the second half of a continued paragraph must print next to
        # its first half, so where this page opens on a paragraph's tail the tail prints first
        # and the picture follows it. Nothing prints between the halves; the picture pays, and
        # may travel one page further if it does not fit behind the tail.
        # Every picture this page holds back: the ones carried in, and any it refuses itself. A
        # picture that ends the page still waiting, while rows after it printed, is an inversion
        # and is named below.
        waiting: list[Item] = list(deferred)
        if deferred:
            unplaced = len(deferred)
            remaining = deferred + remaining
            if len(remaining) > unplaced and remaining[unplaced].continued:
                tail = remaining.pop(unplaced)
                remaining.insert(0, tail)
            deferred = []

        while remaining:
            item = remaining[0]
            height = item.height
            room = capacity - used

            if owner and blocks and item.kind != "image":
                here, opening = owner.get(item.block), owner.get(blocks[0])
                if here and opening and here[0] != opening[0] and here[1] not in JOINING_KINDS:
                    # The page holds one piece. Stated here, at placement, the break costs the
                    # reader nothing: the next page opens the new piece and fills from the rows
                    # that follow it, instead of a cut leaving each piece on its own sheet.
                    reason = Reason(
                        "break",
                        "break.segment-start",
                        {"at": item.block, "kind": here[1], "title": here[2]},
                    )
                    break

            if item.kind == "image":
                # The one home for the rule: geometry.PageBox.picture_box. The front page owes
                # the reader a start, so a front-page picture leaves room for the rows that
                # follow it and for the paragraph that starts the story. If it cannot print at
                # or above its floor beside that paragraph, it defers and the text takes the
                # room; the record names both pages.
                room_for_picture = room
                reserved = 0.0
                if printed_as == 1 and remaining[1:]:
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
                        _deferred(
                            item,
                            page_number,
                            box,
                            room=room_for_picture,
                            free=room,
                            reserved=reserved,
                            why="the front cannot hold the picture and a paragraph that gives "
                            "the reader a start",
                        )
                    )
                    continue
                placed = box.picture_box(_picture_px(item), room_for_picture)
                if placed.defers and blocks:
                    deferred.append(item)
                    remaining.pop(0)
                    findings.append(
                        _deferred(
                            item,
                            page_number,
                            box,
                            room=room_for_picture,
                            free=room,
                            reserved=reserved,
                            why="the picture does not print at or above its floor in the room "
                            "this page has left, so it prints whole on the next page",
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
                    withheld.append(item)
                    remaining.pop(0)
                    continue
                repeats.append((item.device or "device", height))
                repeats_from.append(item.block)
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
                    # The banker's cut (TASK-DK0271): the lines that fit, but never so many that
                    # the rest opens the next page as an orphan. A room that would swallow all but
                    # one line is a decision about *where the cut falls*, not a reason to move the
                    # paragraph whole and leave the page quarter empty.
                    keep = min(int(room // box.line_px), lines - SPLIT_MIN_LINES)
                    if lines >= SPLIT_MIN_PARAGRAPH_LINES and keep >= SPLIT_MIN_LINES:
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
                and printed_as != 1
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

        # A picture that waits while rows that follow it print is an order inversion the reader
        # meets. Two existing rules cause it and both stay: the front page keeps the room for the
        # reader's start, and a continued paragraph's second half prints beside its first half.
        # Neither may be silent, so the page names the picture and the blocks that printed ahead of
        # it (DK0284): the order assertion allows an inversion only where this record names it.
        for waited in (*waiting, *deferred):
            here = blocks.index(waited.block) if waited.block in blocks else len(blocks)
            passed = [block for block in blocks[:here] if block > waited.block]
            if passed:
                findings.append(
                    Finding(
                        "pagination.picture-passed",
                        {
                            "block": waited.block,
                            "page": page_number,
                            "passed": passed,
                            "why": "the picture could not print where it belongs, and rows that "
                            "follow it in the source print first",
                        },
                    )
                )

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
                repeats_from=tuple(repeats_from),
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
            <= furniture.room(box, offset + last.number, roles)
        ):
            moved = previous.blocks[-1]
            # Both pages are stated again from the records of the material they will hold, and
            # from nothing else: a page that is rebuilt is rebuilt whole. The rows are read from
            # the two pages as one (a picture and a repeat live on the page that printed them),
            # then each new page keeps the rows whose block it holds — one assignment rule, the
            # same `records_for` a boundary cut asks.
            whole = replace(
                previous,
                blocks=previous.blocks + last.blocks,
                shrunk=previous.shrunk + last.shrunk,
                pictures=previous.pictures + last.pictures,
                repeats=previous.repeats + last.repeats,
                repeats_from=merged_repeats_from(previous, last),
            )
            kept_previous, kept_last = previous.blocks[:-1], (moved, *last.blocks)
            shrunk_before, pictures_before, repeats_before, sources_before = records_for(
                whole, kept_previous, first=True
            )
            shrunk_after, pictures_after, repeats_after, sources_after = records_for(
                whole, kept_last, first=False
            )
            used_before = charge(kept_previous, pictures_before, repeats_before, by_block)
            used_after = charge(kept_last, pictures_after, repeats_after, by_block)
            # A repeat withheld for space on the page this move empties gets the try the move
            # created. Its room is the receiving page's, after the rows it will print, and it is
            # read from the records above because a picture costs the box it was given.
            carried = _carried_devices(
                withheld,
                kept_last,
                furniture.room(box, offset + last.number, roles) - used_after,
            )
            if carried and len(whole.repeats) == len(whole.repeats_from):
                whole = replace(
                    whole,
                    repeats=whole.repeats
                    + tuple((item.device or "device", item.height) for item in carried),
                    repeats_from=whole.repeats_from + tuple(item.block for item in carried),
                )
                shrunk_after, pictures_after, repeats_after, sources_after = records_for(
                    whole, kept_last, first=False
                )
                used_after = charge(kept_last, pictures_after, repeats_after, by_block)
                # The page that withheld it no longer holds a refusal the artifact contradicts:
                # the repeat prints, so the record of it not fitting beside its block is stale.
                printed = {item.block for item in carried}
                findings = [
                    row
                    for row in findings
                    if not (
                        row.code == "device.withheld-for-space"
                        and row.params.get("block") in printed
                    )
                ]
                withheld = [item for item in withheld if item.block not in printed]
            pages[-2] = Fitted(
                number=previous.number,
                blocks=kept_previous,
                used_px=used_before,
                overflow_px=max(
                    0.0,
                    used_before - furniture.room(box, offset + previous.number, roles),
                ),
                reason=Reason("break", "break.balanced", {"moved": moved, "to": last.number}),
                shrunk=shrunk_before,
                pictures=pictures_before,
                repeats=repeats_before,
                repeats_from=sources_before,
            )
            pages[-1] = Fitted(
                number=last.number,
                blocks=kept_last,
                used_px=used_after,
                overflow_px=max(
                    0.0,
                    used_after
                    - furniture.capacity_for(
                        box, role_for(offset + last.number, roles), offset + last.number
                    ),
                ),
                reason=Reason("break", "break.balanced", {"from": previous.number}),
                shrunk=shrunk_after,
                pictures=pictures_after,
                repeats=repeats_after,
                repeats_from=sources_after,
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


def deferred_from(findings: Sequence[Finding]) -> dict[int, tuple[int, bool]]:
    """Each deferred picture's first page, and whether the reader's start kept the room.

    One author for the move: the `pagination.picture-deferred` record, not a number derived from
    where the picture landed. The first record wins, because a picture may defer twice and the
    first hop is the one the reader's start justified. `reserved_px` is the record's own word for
    that reason, so a story placed after page one — whose start it earned on its own first page —
    is not read as an unexplained reorder.
    """
    left: dict[int, tuple[int, bool]] = {}
    for finding in findings:
        if finding.code != "pagination.picture-deferred":
            continue
        params = finding.params
        block, from_page = params.get("block"), params.get("from_page")
        if block is None or from_page is None:
            continue
        seen = left.get(int(block), (int(from_page), False))
        kept = seen[1] or bool(params.get("reserved_px"))
        left[int(block)] = (min(seen[0], int(from_page)), kept)
    return left
