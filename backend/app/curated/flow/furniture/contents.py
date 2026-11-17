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

from ..blocks import Part, height_of
from ..pieces import item_words
from .head import head, inset
from .page import Owner, own, render, side_by_side, written
from .words import count, edition_words, fact, group_label

#: What the contents records when it had to make itself fit, and the step the page kit gives
#: the move that closes a page by sharing the room there is (§7.5 step 1).
TIGHT = "fit.contents_tight"
COLUMNS = "fit.contents_columns"
CONTINUED = "fit.contents_continued"
FIT_STEP = 1

#: The space above the index, in px (§7.1).
INDEX_GAP_PX = 24

#: One row: the item it names, and its measured parts. The id travels with the parts so a
#: caller never has to work out again which feature a row prints.
Row = tuple[str, list[Part]]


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
    room = inset(style, frame, "contents").bottom_px - frame.margin_top_px
    index = _index(style, plan, cuts, frame.content_px, pages, rundown_page, frame.type_scale)

    full = _rows(
        style, plan, facts, cuts, frame.content_px, pages, "contents-row", frame.type_scale
    )
    if _fits(full, index, room):
        return [
            _page(style, plan, frame, cuts, n, full, index, pages, fit=[], spread=not plan.desks)
        ]
    if plan.desks:
        listed = _rows(
            style,
            plan,
            facts,
            cuts,
            frame.content_px,
            pages,
            "contents-row",
            frame.type_scale,
            empties=False,
        )
        if _fits(listed, index, room):
            return [
                _page(
                    style,
                    plan,
                    frame,
                    cuts,
                    n,
                    listed,
                    index,
                    pages,
                    fit=[],
                    spread=False,
                )
            ]
    tight = _rows(
        style, plan, facts, cuts, frame.content_px, pages, "contents-row-tight", frame.type_scale
    )
    if _fits(tight, index, room):
        save = _saved(full, tight)
        move = _move(TIGHT, rows=len(tight), saved_px=save)
        return [_page(style, plan, frame, cuts, n, tight, index, pages, fit=[move])]

    if len(frame.columns_px) >= 2:
        # A second column is the frame's own: a one-column frame (the phone) has none, so there
        # the rows simply run on to another page rather than pretending to be two columns.
        column = frame.columns_px[0]
        narrow = _rows(
            style, plan, facts, cuts, column, pages, "contents-row-tight", frame.type_scale
        )
        left, right = _split(narrow, max(room - height_of(index) - INDEX_GAP_PX, 0))
        if right and max(_height(left), _height(right)) + height_of(index) + INDEX_GAP_PX <= room:
            move = _move(COLUMNS, rows=len(narrow), column_px=column)
            return [_two_columns(style, plan, frame, cuts, n, left, right, index, pages, [move])]

    groups = _continued(tight, room, height_of(index) + INDEX_GAP_PX)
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
            fit=[move],
            continued=offset > 0,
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
    *,
    empties: bool = True,
) -> list[Row]:
    """One rendered row a feature, in the block the form names, at the width it prints.

    A paper that prints desks lists them instead: one row each, in the reader's order, with the
    page the desk's first item prints on and the desk's line about itself. An empty desk keeps
    its line and states its structured reason, and no page.
    """
    if plan.desks:
        return _desk_rows(style, plan, facts, cuts, width, pages, type_scale, empties=empties)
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


#: A desk row's key: it finds the desk's page, and it is not an item.
DESK_KEY = "_desk:"


def _item(key: str) -> str | None:
    """The item a contents row prints, or None for a desk's row (a desk is not an item)."""
    return None if key.startswith(DESK_KEY) else key


def _desk_rows(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    width: int,
    pages: Mapping[str, int],
    type_scale: TypeScale,
    *,
    empties: bool = True,
) -> list[Row]:
    """One row a desk: its number, name, line about itself and page, or its empty reason.

    A section with nothing new is one quiet line, and it prints only when the page has room for
    it: an empty section must never cost the paper a page (the owner's decision, 16 November).
    """
    from .. import desks

    out: list[Row] = []
    for number, desk in enumerate(plan.desks, start=1):
        if desk.empty is not None and not empties:
            continue
        page = pages.get(f"_desk:{desk.desk_id}", 0)
        values = {
            "desk.number": str(number),
            "desk.name": desk.name,
            "desk.page": str(page),
            "desk.detail": desks.detail(
                style, desk, len(desk.item_ids), facts=facts, ids=desk.item_ids
            ),
            "desk.empty": desks.empty_line(style, desk),
        }
        block = "contents-desk-empty" if desk.empty is not None else "contents-desk"
        parts = render(style, block, values, width, cuts, type_scale=type_scale)
        out.append((f"_desk:{desk.desk_id}", parts))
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


def _fits(rows: Sequence[Row], index: Sequence[Part], room: int) -> bool:
    """Do the rows and the index stand inside the page's room, with room to breathe?"""
    return _height(rows) + height_of(index) + INDEX_GAP_PX <= room


def _height(rows: Sequence[Row]) -> int:
    return sum(height_of(parts) for _item_id, parts in rows)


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
    continued: bool = False,
    spread: bool = True,
) -> Page:
    """One contents page: the rows down the page, then the index at the foot.

    A feature list spreads its rows over the sheet (§5); a desk list stands at its own natural
    rhythm, because a reader reads six sections, not a page of air.
    """
    flow_top = frame.margin_top_px
    room = inset(style, frame, "contents").bottom_px - flow_top
    blocks = [parts for _item_id, parts in rows] + ([list(index)] if index else [])
    owners: list[Owner] = []
    for item_id, parts in rows:
        owners.extend(own(parts, _item(item_id), "contents:list"))
    if index:
        owners.extend(own(index, None, "contents:rundown"))
    parts = _filled(blocks, room) if spread else _stacked_blocks(blocks)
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
        fit=list(fit),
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
) -> Page:
    """Two columns of rows, level at the top, and the index across the foot under them."""
    flow_top = frame.margin_top_px
    column = frame.columns_px[0]
    rows_left = _stacked(left)
    rows_right = _stacked(right)
    both = side_by_side(rows_left, rows_right, column, frame.gutter_px)
    top = max(height_of(rows_left), height_of(rows_right))
    owners: list[Owner] = []
    for item_id, parts in left:
        owners.extend(own(parts, _item(item_id), "contents:list"))
    for item_id, parts in right:
        owners.extend(own(parts, _item(item_id), "contents:list"))
    owners.extend(own(index, None, "contents:rundown"))
    parts = [*both, *_moved(index, top + INDEX_GAP_PX)]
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
    words = style.labels.get(key, "In this edition, continued" if continued else "In this edition")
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


def _stacked_blocks(blocks: Sequence[Sequence[Part]]) -> list[Part]:
    """The rows one under another at their natural height: no air is added to the page."""
    out: list[Part] = []
    y = 0
    for block in blocks:
        out.extend(replace(part, y_px=part.y_px + y) for part in block)
        y += height_of(block)
    return out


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
