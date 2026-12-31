"""The contents: one row a feature in reading order, then the rundown (page kit §5).

Set the way magazine.html sets it: a running head over a rule, then a row a feature with
15 px above it and 16 px under it, its number in a 28 px column, its title, deck and credit
in the middle, and its page number at the right. The rows **fill the page**: the spare height
is spread between them, as the cover spreads its groups, so the page never ends with an empty
lower half.

**And the rows must fit.** A long edition lists more rows than one column holds — the real
heavy day has fourteen and ran over its foot and the folio — so the page makes itself fit in
this order, and records on the page which move it used (§7.5):

1. the full row, deck and all, one column;
2. the tight row, no deck, one column (`fit.contents_tight`);
3. two columns of tight rows, the index across the foot (`fit.contents_columns`);
4. the rows that fit, then the rest on a second page under `In this edition, continued`
   (`fit.contents_continued`).

Every page number comes from `refs` and every count from the plan: the contents prints what
the edition did, never a number a hand typed. Each row carries the item it names and the
plan's `contents:list` group, so the parity rig can read the page without guessing.

**A paper that prints desks indexes the active day** (§14.7, owner 18 November 2026). One
row a desk that has material: its number, name, format, one line of what it holds and its
page. A desk with nothing new prints no row; the quiet desks share one discreet line, built
from their `desk/empty/no_new_items` reasons. A desk with items but no room keeps its row
and says `no_room`. Below the list the page prints each active desk's minutes of the
sitting and the room reason it got them by (§14.4), then one note on why the order is the
reader's. The same fit moves carry the desks list and the minutes below it; a page that
would otherwise overflow condenses the why lines (`fit.contents_condensed`) before it
drops a desk's detail or spills to a second page.

**The page states the day's shape.** A desk paper's running head names how many desks are
alive and how much there is to read (`3 desks · 43 min to read`), so a thin day reads as a
quiet day and not as a shortfall (DK0414's rung 2).

**The page ends with air.** `FOOT_AIR_PX` is the intentional foot margin: the flow's room
ends 48 px above the foot, the rows spread to that edge, and the fit moves above keep the
margin instead of filling to the last pixel (owner, 18 November 2026).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.common import FitCode
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, Primitive
from app.curated.contracts.style import Frame, Style, TypeScale
from app.curated.typeset import Cut

from ..block_parts import Part
from ..column_items import item_words
from ..keyed import Keyed
from ..measure.block_layout import height_of
from .contents_extras import extras
from .desk_contents import QUIET, Row, Tail, desk_rows, desk_tail, item_of, shape, why_lines
from .head import head, inset
from .page_build import Owner, own, render, side_by_side, written
from .page_words import count, edition_words, fact, group_label

#: What the contents records when it had to make itself fit, and the step the page kit gives
#: the move that closes a page by sharing the room there is (§7.5 step 1).
TIGHT = "fit.contents_tight"
COLUMNS = "fit.contents_columns"
CONTINUED = "fit.contents_continued"
#: The move that cuts the minutes' why lines — the page's lowest-priority rows — before it
#: drops a desk's detail or spills to a second page (§14.7's foot margin).
CONDENSED = "fit.contents_condensed"

#: The quiet page's stated field: the measured band between the index at the head and the
#: minutes at the foot. A thin day never scatters arbitrary gaps; it holds one field whose
#: height the page records (§12.4, round 9).
QUIET_FIELD = "fit.contents_quiet_field"
FIT_STEP = 1

#: The space above the index, in px (§7.1).
INDEX_GAP_PX = 24

#: The page's intentional foot margin, in px (§14.7, owner 18 November 2026): "a page ends
#: with an intentional foot margin, preserved by cutting lower-priority rows, never by
#: filling to the last pixel." Two body lines of a4 (19 px) and a little more on the phone;
#: the fit moves below keep this air instead of spreading the last line onto the foot.
FOOT_AIR_PX = 48


def contents_pages(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    *,
    n: int = 2,
    refs: Mapping[str, int] | None = None,
    rundown_page: int = 0,
    desk_pages: Mapping[str, int] | None = None,
) -> list[Page]:
    """The contents: the features in reading order, then the rundown, in the form that fits.

    A paper that prints desks lists the desks instead, each with its page: the reader's order
    is the desk order, and an empty desk keeps its line and prints no page (DK0382's brief).
    """
    pages = dict(refs or {})
    if desk_pages is not None:
        pages.update({f"_desk:{desk}": page for desk, page in desk_pages.items()})
    room = _room(style, frame)
    index = _index(style, plan, cuts, frame.content_px, pages, rundown_page, frame.type_scale)
    extra = extras(style, plan, facts, cuts, frame, pages)
    tail = [*desk_tail(style, plan, frame, cuts, pages=pages), *extra]
    condensed = (
        [
            *desk_tail(style, plan, frame, cuts, condensed=True, pages=pages),
            *extras(style, plan, facts, cuts, frame, pages, compact=True),
        ]
        if plan.desks
        else extras(style, plan, facts, cuts, frame, pages, compact=True)
    )

    full = _rows(
        style, plan, facts, cuts, frame.content_px, pages, "contents-row", frame.type_scale
    )
    if _fits(full, index, room, tail):
        return [_page(style, plan, frame, cuts, n, full, index, pages, fit=[], tail=tail)]
    if plan.desks and _fits(full, index, room, condensed):
        return [
            _page(
                style,
                plan,
                frame,
                cuts,
                n,
                full,
                index,
                pages,
                fit=[_move(CONDENSED, cuts=why_lines(plan))],
                tail=condensed,
            )
        ]
    tight = _rows(
        style, plan, facts, cuts, frame.content_px, pages, "contents-row-tight", frame.type_scale
    )
    if not plan.desks and _fits(tight, index, room, tail):
        save = _saved(full, tight)
        move = _move(TIGHT, rows=len(tight), saved_px=save)
        return [_page(style, plan, frame, cuts, n, tight, index, pages, fit=[move], tail=tail)]
    if plan.desks and _fits(tight, index, room, condensed):
        save = _saved(full, tight)
        moves = [_move(TIGHT, rows=len(tight), saved_px=save)]
        if not _fits(tight, index, room, tail):
            moves.append(_move(CONDENSED, cuts=why_lines(plan)))
        return [_page(style, plan, frame, cuts, n, tight, index, pages, fit=moves, tail=condensed)]

    if len(frame.columns_px) >= 2:
        # A second column is the frame's own: a one-column frame (the phone) has none, so there
        # the rows simply run on to another page rather than pretending to be two columns.
        column = frame.columns_px[0]
        narrow = _rows(
            style, plan, facts, cuts, column, pages, "contents-row-tight", frame.type_scale
        )
        lower = _tail_height(condensed) + height_of(index) + INDEX_GAP_PX
        left, right = _split(narrow, max(room - lower, 0))
        if right and max(_height(left), _height(right)) + lower <= room:
            move = _move(COLUMNS, rows=len(narrow), column_px=column)
            return [
                _two_columns(
                    style, plan, frame, cuts, n, left, right, index, pages, [move], condensed
                )
            ]

    # A continuation page still keeps the foot margin: the tail rides the last page only. The
    # last page's tail is decided here, once: the room the split gives back and the tail it
    # prints must be the same tail, or the last page prints why lines into the margin.
    keeps_full_tail = _fits([], index, room, tail)
    chosen = tail if keeps_full_tail else condensed
    extra = [_move(CONDENSED, cuts=why_lines(plan))] if plan.desks and not keeps_full_tail else []
    tail_px = _tail_height(chosen) + height_of(index) + (INDEX_GAP_PX if chosen or index else 0)
    groups = _continued(tight, room, tail_px)
    move = _move(CONTINUED, pages=len(groups), rows=len(tight))
    return [
        _page(
            style,
            plan,
            frame,
            cuts,
            n + offset,
            group,
            index if offset == len(groups) - 1 else [],
            pages,
            fit=[move, *extra],
            continued=offset > 0,
            tail=chosen if offset == len(groups) - 1 else (),
        )
        for offset, group in enumerate(groups)
    ]


def contents_page(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    *,
    n: int = 2,
    refs: Mapping[str, int] | None = None,
    rundown_page: int = 0,
    desk_pages: Mapping[str, int] | None = None,
) -> Page:
    """The contents as one page: the first of `contents_pages`.

    `flow.book` still prints one contents page and sets the body's page numbers from it, so
    this is the shape that call site reads. A caller that can print two pages takes
    `contents_pages` and `contents_page_count` instead.
    """
    return contents_pages(
        style,
        plan,
        facts,
        cuts,
        frame,
        n=n,
        refs=refs,
        rundown_page=rundown_page,
        desk_pages=desk_pages,
    )[0]


def contents_page_count(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
) -> int:
    """How many pages the contents needs, before any page number is known (§5).

    The rows print page numbers, and the numbers come from pages poured after an offset this
    count sets, so it has to be answerable with no `refs` at all: no row's height depends on
    the number printed beside it.
    """
    return len(contents_pages(style, plan, facts, cuts, frame, refs={}))


def _rows(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    width: int,
    pages: Mapping[str, int],
    block: str,
    type_scale: TypeScale,
) -> list[Row]:
    """One rendered row a feature, in the block the form names, at the width it prints.

    A paper that prints desks lists them instead: one row each, in the reader's order, with the
    page the desk's first item prints on and the desk's line about itself. An empty desk keeps
    its line and states its structured reason, and no page.
    """
    if plan.desks:
        return desk_rows(style, plan, facts, cuts, width, pages, type_scale)
    read = {feature.item_id for feature in plan.features}
    out: list[Row] = []
    for number, item_id in enumerate((one for one in plan.order if one in read), start=1):
        item = fact(facts, item_id)
        parts = render(
            style,
            block,
            {
                **item_words(style, item),
                "feature.number": str(number),
                "feature.page": str(pages.get(item_id, 0)),
            },
            width,
            cuts,
            item=item,
            type_scale=type_scale,
        )
        out.append((item_id, parts))
    return out


def _index(
    style: Style,
    plan: EditorialPlan,
    cuts: Mapping[str, Cut],
    width: int,
    pages: Mapping[str, int],
    rundown_page: int,
    type_scale: TypeScale,
) -> list[Part]:
    """The rundown's line: its count and its page, then the count in each group."""
    if plan.desks:
        # The desks' rows carry the rundown: the digest desk is the last desk (§8.0).
        return []
    del pages
    # A page the plan did not resolve is not a page: `page 0` is never printed. The block's
    # own words are `The rundown, {rundown.more}, page {rundown.page}` (the style's), so the
    # slot states the number and never a zero; the style decides how it reads without one.
    return render(
        style,
        "contents-index",
        {
            **edition_words(style, plan),
            "rundown.page": str(rundown_page) if rundown_page else "",
            "rundown.groups": "   ".join(
                f"{group_label(style, group.group_id)} {count(style, len(group.item_ids))}"
                for group in plan.rundown
            ),
        },
        width,
        cuts,
        type_scale=type_scale,
    )


def _room(style: Style, frame: Frame) -> int:
    """The height the page may fill: its flow's room less the intentional foot margin (§14.7)."""
    return inset(style, frame, "contents").bottom_px - frame.margin_top_px - FOOT_AIR_PX


def _fits(rows: Sequence[Row], index: Sequence[Part], room: int, tail: Sequence[Tail] = ()) -> bool:
    """Do the rows, the blocks below them and the index stand inside the page's room?"""
    return _height(rows) + _tail_height(tail) + height_of(index) + INDEX_GAP_PX <= room


def _height(rows: Sequence[Row]) -> int:
    return sum(height_of(parts) for _item_id, parts in rows)


def _tail_height(tail: Sequence[Tail]) -> int:
    return sum(height_of(parts) for _group_id, parts in tail)


def _saved(full: Sequence[Row], tight: Sequence[Row]) -> int:
    """How many pixels the tight form saved: what the record says it did."""
    return max(_height(full) - _height(tight), 0)


def _move(code: str, **params: int) -> FitCode:
    return FitCode(step=FIT_STEP, code=code, params=dict(params))


def _split(rows: Sequence[Row], room: int) -> tuple[list[Row], list[Row]]:
    """The rows in two columns: the first keeps what fits in half the room the index leaves."""
    half = min(room, _height(rows) // 2)
    left: list[Row] = []
    right: list[Row] = []
    for row in rows:
        if not right and _height(left) + height_of(row[1]) <= half:
            left.append(row)
        else:
            right.append(row)
    return left, right


def _continued(rows: Sequence[Row], room: int, tail_px: int) -> list[list[Row]]:
    """The rows split over as many pages as they need, the index closing the last one (§5).

    The page count comes first, from what fits; then the rows are shared fairly between those
    pages, so eleven rows over two pages print six and five rather than eleven and none. A
    frame narrow enough to need four pages gets four, and the index rides on the last.
    """
    if not rows:
        return [[]]
    heights = [height_of(row[1]) for row in rows]
    pages = _pages_needed(heights, room, tail_px)
    caps = [room] * (pages - 1) + [max(room - tail_px, 1)]
    groups: list[list[Row]] = []
    left = list(rows)
    for number, cap in enumerate(caps):
        share = sum(height_of(row[1]) for row in left) / max(len(caps) - number, 1)
        take: list[Row] = []
        used = 0
        while left:
            height = height_of(left[0][1])
            if used + height > cap or (take and used >= share):
                break
            take.append(left.pop(0))
            used += height
        if not take:
            take.append(left.pop(0))
        groups.append(take)
    if left:
        groups[-1].extend(left)
    return groups


def _pages_needed(heights: Sequence[int], room: int, tail_px: int) -> int:
    """How many pages the rows need: each fills `room`, and the last one also holds the index."""
    pages = 1
    used = 0
    for height in heights:
        if used + height > room and used:
            pages += 1
            used = 0
        used += height
    # The last page carries the index: ask for one more page when it cannot.
    if used + tail_px > room and pages < len(heights):
        pages += 1
    return pages


def row_ref(key: str, pages: Mapping[str, int]) -> int | None:
    """The page a contents row points at, from the number the row already prints.

    A desk's row points at the page its first item prints on; a read's row points at its own
    page. Both are entries in `pages` (a desk is keyed `_desk:<id>`, a read by its item), and
    a row the edition gave no page — a desk with items and no room — points nowhere: the
    reader turns to no page rather than to page 0.
    """
    number = pages.get(key)
    return number if number else None


def _page(
    style: Style,
    plan: EditorialPlan,
    frame: Frame,
    cuts: Mapping[str, Cut],
    n: int,
    rows: Sequence[Row],
    index: Sequence[Part],
    pages: Mapping[str, int],
    *,
    fit: Sequence[FitCode],
    tail: Sequence[Tail] = (),
    continued: bool = False,
) -> Page:
    """One contents page: the rows down the page, what follows them, then the index at the foot.

    A feature list spreads its rows over the sheet (§5); a desk list spreads its rows and the
    minutes that follow them up to the flow's foot, which stops `FOOT_AIR_PX` above the page's
    foot, so the page ends on an intentional margin and no lower half apologises (§14.7).
    """
    flow_top = frame.margin_top_px
    room = _room(style, frame)
    quiet = [(group, block) for group, block in tail if group == QUIET]
    foot = [(group, block) for group, block in tail if group != QUIET]
    blocks = (
        [parts for _item_id, parts in rows]
        + [block for _group, block in quiet]
        + [block for _group, block in foot]
        + ([list(index)] if index else [])
    )
    owners: list[Owner] = []
    for item_id, parts in rows:
        owners.extend(own(parts, item_of(item_id), "contents:list", row_ref(item_id, pages)))
    for group_id, parts in quiet + foot:
        owners.extend(own(parts, None, group_id))
    if index:
        owners.extend(own(index, None, "contents:rundown"))
    moves = list(fit)
    natural = _height(rows) + _tail_height(tail) + height_of(index)
    natural += INDEX_GAP_PX if blocks else 0
    step = (room - natural) // max(len(blocks) - 1, 1)
    if tail and not continued and step > 3 * frame.line_px:
        # A thin day has two zones: the index at the head, the minutes and the order note at
        # the foot, and one measured field between them. A page never scatters its spare room
        # as arbitrary gaps (§12.4); the field it leaves is stated on the page.
        parts, field = _two_zones(rows, quiet, foot, index, room)
        moves.append(_move(QUIET_FIELD, field_px=field))
    else:
        parts = _filled(blocks, room)
    primitives, deepest = written(parts, frame, owners=owners, top_px=flow_top)
    return Page(
        n=n,
        role="contents",
        section="contents",
        primitives=[
            *_head(style, plan, frame, cuts, continued),
            *primitives,
        ],
        refs=dict(pages),
        fit=moves,
        slack_px=_slack(style, frame, deepest),
    )


def _two_columns(
    style: Style,
    plan: EditorialPlan,
    frame: Frame,
    cuts: Mapping[str, Cut],
    n: int,
    left: Sequence[Row],
    right: Sequence[Row],
    index: Sequence[Part],
    pages: Mapping[str, int],
    fit: Sequence[FitCode],
    tail: Sequence[Tail] = (),
) -> Page:
    """Two columns of rows, level at the top, then the minutes and the index across the foot."""
    flow_top = frame.margin_top_px
    column = frame.columns_px[0]
    rows_left = _stacked(left)
    rows_right = _stacked(right)
    both = side_by_side(rows_left, rows_right, column, frame.gutter_px)
    top = max(height_of(rows_left), height_of(rows_right))
    owners: list[Owner] = []
    for item_id, parts in left:
        owners.extend(own(parts, item_of(item_id), "contents:list", row_ref(item_id, pages)))
    for item_id, parts in right:
        owners.extend(own(parts, item_of(item_id), "contents:list", row_ref(item_id, pages)))
    parts = [*both]
    for group_id, block in tail:
        parts.extend(_moved(block, top + INDEX_GAP_PX))
        owners.extend(own(block, None, group_id))
    if tail:
        top += _tail_height(tail) + INDEX_GAP_PX
    parts.extend(_moved(index, top + INDEX_GAP_PX))
    owners.extend(own(index, None, "contents:rundown"))
    primitives, deepest = written(parts, frame, owners=owners, top_px=flow_top)
    return Page(
        n=n,
        role="contents",
        section="contents",
        slack_px=_slack(style, frame, deepest),
        primitives=[
            *_head(style, plan, frame, cuts, False),
            *primitives,
        ],
        refs=dict(pages),
        fit=list(fit),
    )


def _two_zones(
    rows: Sequence[Row],
    quiet: Sequence[Tail],
    foot: Sequence[Tail],
    index: Sequence[Part],
    room: int,
) -> tuple[list[Part], int]:
    """The thin page's composition: the index at the head, the apparatus at the foot.

    Both zones keep the index's fixed step between their blocks; the field between them is the
    one deliberate band, returned in px so the page can state it. `(parts, field_px)`.
    """
    parts: list[Part] = []
    y = 0
    for block in [one for _id, one in rows] + [one for _group, one in quiet]:
        if y:
            y += INDEX_GAP_PX
        parts.extend(_moved(block, y))
        y += height_of(block)
    top_px = y
    foot_px = sum(height_of(block) for _group, block in foot)
    foot_px += INDEX_GAP_PX * max(len(foot) - 1, 0)
    if index:
        foot_px += height_of(index) + (INDEX_GAP_PX if foot else 0)
    foot_top = max(room - foot_px, top_px)
    # The field is measured in ink: the foot block's first line stands below its own top glue,
    # and the reader sees that line, not the block's nominal edge.
    lead = min((part.y_px for part in foot[0][1]), default=0) if foot else 0
    field = max(foot_top + lead - top_px, 0)
    y = foot_top
    for _group, block in foot:
        parts.extend(_moved(block, y))
        y += height_of(block) + INDEX_GAP_PX
    if index:
        parts.extend(_moved(index, y))
    return parts, field


def _slack(style: Style, frame: Frame, deepest_px: int) -> int:
    """The room the page leaves at its flow's foot: what `Page.slack_px` means for a body page.

    The rows spread to the foot when they can (page kit §5, "spread as the cover is"), so a
    contents page normally records 0. A continuation page with two rows cannot, and a record of
    0 there is a claim the critic is right to refuse: this is the true number.
    """
    return max(inset(style, frame, "contents").bottom_px - deepest_px, 0)


def _head(
    style: Style, plan: EditorialPlan, frame: Frame, cuts: Mapping[str, Cut], continued: bool
) -> list[Primitive]:
    """The running head: `In this edition`, or its continuation on the second page (§5)."""
    key = "contents.continued" if continued else "contents.head"
    words: str | Keyed = style.labels.get(
        key, "In this edition, continued" if continued else "In this edition"
    )
    # A desk paper states the day's shape in its running head: how many desks are alive and
    # how much there is to read, so a thin day reads as a quiet day, not a shortfall
    # (DK0414's rung 2). The head has one slot, so the shape rides beside the page's name,
    # and both of its figures carry their ledger keys (`edition.desks`, `edition.read`).
    if plan.desks and not continued:
        said = shape(style, plan)
        words = Keyed(f"{words} · {said}", said.numbers)
    return head(style, plan, frame, section=words, label=plan.label, cuts=cuts)


def _stacked(rows: Sequence[Row]) -> list[Part]:
    """Rows one under another with no spreading: their natural height."""
    out: list[Part] = []
    y = 0
    for _item_id, parts in rows:
        out.extend(replace(part, y_px=part.y_px + y) for part in parts)
        y += height_of(parts)
    return out


def _moved(parts: Sequence[Part], top_px: int) -> list[Part]:
    """A block moved down the page, keeping its own shape."""
    return [replace(part, y_px=part.y_px + top_px) for part in parts]


def _filled(blocks: Sequence[Sequence[Part]], room_px: int) -> list[Part]:
    """The rows one under another, with the page's spare height spread between them."""
    heights = [height_of(block) for block in blocks]
    spare = room_px - sum(heights)
    gaps = max(len(blocks) - 1, 1)
    extra = max(spare // gaps, 0)
    out: list[Part] = []
    y = 0
    for index, block in enumerate(blocks):
        if index:
            y += extra
        out.extend(replace(part, y_px=part.y_px + y) for part in block)
        y += heights[index]
    return out
