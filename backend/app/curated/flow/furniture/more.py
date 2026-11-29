"""The last page of the edition: what the paper could not print earlier, and an ending.

More is an ending, not a second rundown. It has three levels, as the back of a magazine has:
a desk and how many of its items stand here, a source and its count, then the titles a
reader can choose from with their minutes at the right. Each level prints its own number
from one set (the collector's), so the head's figure, the desk counts, the source counts and
the fronts' closing lines cannot disagree.

Nothing here is placed by hand: every block is measured at its column's width and stacked at
its measured height, so no two text boxes can share a pixel. A4 fills its two columns; the
phone fills its one column and continues onto another page rather than shrinking the type.
The edition's one ending — the printer's mark and the goodbye — lands at the foot of the
last of these pages (`move_close`), so the paper closes where it stops.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from app.curated.contracts.common import FitCode
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, Primitive, TextLine
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut, width_px

from ..block_layout import height_of
from ..blocks import Part
from ..keyed import Keyed, joined, keyed
from ..more_entries import MoreEntries, MoreEntry
from .end import END_FOOT_AIR_PX, END_MARK, END_MARK_GAP_PX
from .page import Owner, blank, render, written

#: The page's own name in the head. Furniture, never an item's words.
TITLE = "More"

#: What a continuation page's head says instead of a second figure: the back ran long, and
#: the reader is told where they are rather than shown a number that would double the first.
CONTINUED = "continued"

#: The air between the last row and the way into the colophon. Furniture keeps its own gap;
#: the closing mark and goodbye keep theirs (`end.py`), so the two feet cannot share a pixel.
COLOPHON_GAP_PX = 12

#: The air after a ruled row, before the next unit in the same column. The page kit asks for
#: six pixels or more between a row's text and its rules; the mockup uses eleven below its
#: border, but the written rule wins and six keeps more rows within the back page. A column
#: drops the lead after its last row, so the foot and the colophon gap keep their distance.
ROW_LEAD_PX = 6


@dataclass(frozen=True)
class _Unit:
    """One measured part of the back page: a head, a kicker or a row, and who it names."""

    parts: tuple[Part, ...]
    owners: tuple[Owner, ...]
    starts: bool = False  # a desk or source head: never the last thing in a column
    source: str = ""  # the source a row belongs to, for the `continued` kicker
    lead: int = 0  # air after this unit's rule, before the next unit in the column

    def height(self) -> int:
        return height_of(list(self.parts))


def _column_height(units: Sequence[_Unit]) -> int:
    """A column's used height: the units' measured heights and the leads between them."""
    return sum(unit.height() for unit in units) + sum(unit.lead for unit in units[:-1])


def more_pages(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    entries: MoreEntries,
    frame: Frame,
    cuts: Mapping[str, Cut],
    *,
    first: int = 1,
    colophon_page: int = 0,
) -> list[Page]:
    """The back page, and its continuation when the day will not fit one page.

    A day that owes nothing prints nothing. Otherwise every entry prints: the page's own
    measured room decides how many go on each page, never a count of rows.
    """
    if entries.is_empty():
        return []
    cue = _cue(style, frame, cuts, colophon_page)
    room = (
        frame.height_px
        - frame.margin_top_px
        - frame.margin_bottom_px
        - _head(style, entries, frame, cuts).height()
        - _closing_room(frame)
        - cue.height()
        - COLOPHON_GAP_PX
    )
    # Columns stand side by side: each one may use the page's whole height. The head is
    # already taken off, so a second column is a second full column, never half a page.
    per_column = room
    left = _units(style, plan, facts, entries, frame, cuts)
    pages: list[Page] = []
    while left:
        head = _head(style, entries, frame, cuts) if not pages else _continued(style, frame, cuts)
        columns_parts, left = _pour(left, per_column, len(frame.columns_px))
        pages.append(
            _page(
                head,
                _continued_columns(style, columns_parts, frame, cuts),
                frame,
                entries,
                n=first + len(pages),
                cue=cue if not left else None,
            )
        )
    return pages


def _cue(style: Style, frame: Frame, cuts: Mapping[str, Cut], page: int) -> _Unit:
    """The one quiet page reference at the foot of the last More page (decision 33).

    Print has no URL to open: the cue names the paper's own colophon page, which flow
    composes after this one.
    """
    words = style.labels.get("more.colophon", "How this paper was made")
    parts = render(
        style,
        "more-colophon",
        {"more.colophon": f"{words} · p. {page}" if page else words},
        frame.content_px,
        cuts,
        type_scale=frame.type_scale,
    )
    return _Unit(tuple(parts), tuple((None, "more:colophon") for _ in parts))


def _head(style: Style, entries: MoreEntries, frame: Frame, cuts: Mapping[str, Cut]) -> _Unit:
    """`More` at the left and what the back stands for at the right, in the paper's ink."""
    figure = joined(
        [
            keyed(_count(entries, "more.items"), _tally(len(entries.entries), "item")),
            keyed(_count(entries, "more.sources"), _tally(_sources(entries), "source")),
            keyed(_count(entries, "more.desks"), _tally(_desk_count(entries), "desk")),
        ],
        "  ·  ",
    )
    parts = render(
        style,
        "more-head",
        {"more.figure": figure},
        frame.content_px,
        cuts,
        type_scale=frame.type_scale,
    )
    return _Unit(tuple(parts), tuple(blank(parts)))


def _continued(style: Style, frame: Frame, cuts: Mapping[str, Cut]) -> _Unit:
    parts = render(
        style,
        "more-head",
        {"more.figure": CONTINUED},
        frame.content_px,
        cuts,
        type_scale=frame.type_scale,
    )
    return _Unit(tuple(parts), tuple(blank(parts)))


def _units(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    entries: MoreEntries,
    frame: Frame,
    cuts: Mapping[str, Cut],
) -> list[_Unit]:
    """Every unit the page can print, in reading order: desk head, source head, rows."""
    width = frame.columns_px[0] if len(frame.columns_px) > 1 else frame.content_px
    scale = frame.type_scale
    out: list[_Unit] = []
    for desk_id, rows in entries.by_desk().items():
        parts = render(
            style,
            "more-desk",
            {
                "desk.name": _desk_name(plan, desk_id),
                "desk.count": keyed(_count(entries, f"more.desk.{desk_id}"), str(len(rows))),
            },
            width,
            cuts,
            type_scale=scale,
        )
        out.append(_Unit(tuple(parts), tuple(blank(parts)), starts=True))
        for group in _by_source(rows):
            label = group[0].source
            if label:
                kicker = render(
                    style,
                    "more-source",
                    {"source.name": label, "source.count": str(len(group))},
                    width,
                    cuts,
                    type_scale=scale,
                )
                out.append(_Unit(tuple(kicker), tuple(blank(kicker)), starts=True))
            out.extend(_row(style, facts, entry, desk_id, frame, cuts, width) for entry in group)
    return out


def _row(
    style: Style,
    facts: Mapping[str, ItemFacts],
    entry: MoreEntry,
    desk_id: str,
    frame: Frame,
    cuts: Mapping[str, Cut],
    width: int,
) -> _Unit:
    """One title and its minutes, ruled under, owned by the item so the critic can bind it."""
    length = entry.length or Keyed(style.labels.get("more.no_length", "—"))
    parts = render(
        style,
        "more-row",
        {"item.title": entry.title, "item.length": length},
        width,
        cuts,
        item=facts.get(entry.item_id),
        type_scale=frame.type_scale,
    )
    owner: Owner = (entry.item_id, f"more:desk:{desk_id}")
    return _Unit(tuple(parts), tuple([owner] * len(parts)), source=entry.source, lead=ROW_LEAD_PX)


def _pour(
    units: list[_Unit], per_column: int, columns: int
) -> tuple[list[list[_Unit]], list[_Unit]]:
    """Pour the units down the frame's columns and return what the next page must carry.

    When everything fits in this page's columns, the columns are BALANCED — a back page whose
    right column stops halfway reads as a page that ran out, not as a page that ended. When it
    does not fit, each column is filled to its foot and the rest travels to the next page.

    A head is never left alone at a column's foot: it needs its first row beside it, or it
    travels to the next column (`starts`).
    """
    left = list(units)
    total = _column_height(left)
    if columns > 1 and total <= per_column * columns:
        balanced, over = _balanced(left, per_column, columns)
        if not over:
            return balanced, []
    out: list[list[_Unit]] = []
    for _column in range(columns):
        # `_take` consumes from `left` itself; slicing it again would skip a whole column of
        # units and send rows that never printed to the next page (ADR-0101 §1).
        out.append(_take(left, per_column))
    return out, left


def _balanced(
    units: list[_Unit], per_column: int, columns: int
) -> tuple[list[list[_Unit]], list[_Unit]]:
    """The same units in the frame's columns, each column as tall as its neighbour.

    Every column takes at least one unit and stops at its own share of what is left, so the
    last column takes the rest rather than leaving one unit behind for a column that does
    not exist. A unit that will not fit even the last column's foot is the caller's to pour
    greedily: nothing is dropped.
    """
    out: list[list[_Unit]] = []
    left = list(units)
    for column in range(columns):
        if not left:
            out.append([])
            continue
        share = _column_height(left) / (columns - column)
        taken: list[_Unit] = []
        height = 0
        while left:
            candidate = height + (taken[-1].lead if taken else 0) + left[0].height()
            if taken and (candidate > per_column or height >= share):
                break
            # A column stops where its foot stands nearest its neighbour's: taking one unit
            # past the share is right when that ends closer than stopping short does.
            if (
                taken
                and candidate > share
                and candidate - share >= share - height
                and len(left) > 1
            ):
                break
            height = candidate
            taken.append(left.pop(0))
        out.append(_with_its_row(taken, left))
    # A unit the balance left behind is the caller's to pour greedily: nothing is dropped.
    return out, left


def _take(units: list[_Unit], per_column: int) -> list[_Unit]:
    """As many units as fit one column, never ending the column on a head."""
    taken: list[_Unit] = []
    height = 0
    while taken or units:
        if not units:
            break
        before = taken[-1].lead if taken else 0
        held = units[0].lead + _first_row_height(units) if units[0].starts else 0
        needed = before + units[0].height() + held
        if height + needed > per_column and taken:
            break
        height += before + units[0].height()
        taken.append(units.pop(0))
    return _with_its_row(taken, units)


def _with_its_row(taken: list[_Unit], left: list[_Unit]) -> list[_Unit]:
    """A column that ends on a head borrows its first row; with no row to borrow, it gives up."""
    while taken and taken[-1].starts:
        if left and not left[0].starts:
            taken.append(left.pop(0))
            break
        if left:
            left.insert(0, taken.pop())
            continue
        taken.pop()
    return taken


def _continued_columns(
    style: Style, columns: list[list[_Unit]], frame: Frame, cuts: Mapping[str, Cut]
) -> list[list[_Unit]]:
    """A column that starts inside a group says so: `<source>, continued`, as the mockup does.

    A reader who turns to the second column must know whose rows these are; without the
    kicker the page begins mid-list, which reads as a missing head, not as a continuation.
    """
    width = frame.columns_px[0] if len(frame.columns_px) > 1 else frame.content_px
    out: list[list[_Unit]] = []
    for at, column in enumerate(columns):
        if at and column and not column[0].starts and column[0].source:
            values = {"source.name": column[0].source, "source.count": CONTINUED}
            parts = render(
                style,
                "more-source-continued",
                values,
                width,
                cuts,
                type_scale=frame.type_scale,
            )
            column = [_Unit(tuple(parts), tuple(blank(parts)), starts=True), *column]
        out.append(column)
    return out


def _written(units: list[_Unit]) -> tuple[list[Part], list[Owner]]:
    """One column's parts, each stacked under the last, and who they name.

    The lead belongs between units: the last row keeps its own foot, with no air added
    below its rule. Packing charges the same leads `_column_height` measures.
    """
    parts: list[Part] = []
    owners: list[Owner] = []
    y = 0
    for at, unit in enumerate(units):
        parts.extend(replace(part, y_px=part.y_px + y) for part in unit.parts)
        owners.extend(unit.owners)
        y += unit.height() + (unit.lead if at + 1 < len(units) else 0)
    return parts, owners


def _first_row_height(units: list[_Unit]) -> int:
    """The height of the first row under a head, or 0 when no row follows it."""
    for unit in units[1:3]:
        if not unit.starts:
            return unit.height()
    return 0


def _page(
    head: _Unit,
    columns: list[list[_Unit]],
    frame: Frame,
    entries: MoreEntries,
    *,
    n: int,
    cue: _Unit | None = None,
) -> Page:
    """The page record: its rows, its ids, its fit code and the room it left at the foot."""
    width = frame.columns_px[0] if len(frame.columns_px) > 1 else frame.content_px
    gutter = frame.gutter_px if len(frame.columns_px) > 1 else 0
    parts: list[Part] = list(head.parts)
    owners: list[Owner] = list(head.owners)
    # The head stands above the columns: its measured height is the columns' datum, or the
    # first desk head would print on top of the page's own name (the overlap falsifier).
    top = height_of(list(head.parts))
    for side, units in enumerate(columns):
        column, column_owners = _written(units)
        parts.extend(
            replace(part, x_px=part.x_px + side * (width + gutter), y_px=part.y_px + top)
            for part in column
        )
        owners.extend(column_owners)
    if cue is not None:
        base = top + max((_column_height(column) for column in columns), default=0)
        parts.extend(replace(part, y_px=part.y_px + base + COLOPHON_GAP_PX) for part in cue.parts)
        owners.extend(cue.owners)
    primitives, deepest = written(parts, frame, owners=owners)
    # One row prints several shapes of the same item (its title, its minutes); the page names
    # the item once, in reading order.
    ids = list(dict.fromkeys(one for one in (p.item_id for p in primitives) if one))
    bottom = frame.height_px - frame.margin_bottom_px
    return Page(
        n=n,
        role="body",
        section="more",
        stock=False,
        slack_px=max(bottom - END_FOOT_AIR_PX - deepest, 0),
        primitives=primitives,
        fit=[FitCode(step=5, code="fit.more_last_page", params={"rows": len(ids)})],
        rids=ids,
        refs=dict.fromkeys(ids, n),
    )


def _closing_room(frame: Frame) -> int:
    """The room the mark and the goodbye keep at the foot, held back from the index.

    The goodbye wraps: it can take three lines on the phone and two on A4, so the reserve is
    the field, the gap and three lines. A shorter goodbye leaves a finger of air, which is
    what an ending wants; a longer one must never print on the last row (the first shot).
    """
    return END_FOOT_AIR_PX + END_MARK_GAP_PX + 3 * frame.line_px


def _by_source(rows: Sequence[MoreEntry]) -> list[list[MoreEntry]]:
    """The desk's rows grouped by source, in the order the collector set them."""
    out: list[list[MoreEntry]] = []
    for entry in rows:
        if out and out[-1][0].source_id == entry.source_id:
            out[-1].append(entry)
        else:
            out.append([entry])
    return out


def _desk_name(plan: EditorialPlan, desk_id: str) -> str:
    desk = next((one for one in plan.desks if one.desk_id == desk_id), None)
    return desk.name if desk is not None else desk_id


def _count(entries: MoreEntries, key: str):
    return next((number for number in entries.counts if number.key == key), None)


def _sources(entries: MoreEntries) -> int:
    return len({entry.source_id for entry in entries.entries})


def _desk_count(entries: MoreEntries) -> int:
    return len({entry.desk_id for entry in entries.entries})


def _tally(count: int, noun: str) -> str:
    """A number and its noun, agreeing: one item, two items (never `1 items`)."""
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def point_cue(pages: Sequence[Page], page_n: int, cuts: Mapping[str, Cut]) -> list[Page]:
    """State the colophon page in More's foot, after the page count is really known.

    The cue's words are measured with the same cut and size as every other line, so the
    page reference never claims a width the type does not take.
    """
    out: list[Page] = []
    for page in pages:
        primitives: list[Primitive] = []
        for primitive in page.primitives:
            if primitive.group_id != "more:colophon" or not primitive.lines:
                primitives.append(primitive)
                continue
            if primitive.cut is None or primitive.size_px is None:
                primitives.append(primitive)
                continue
            line = primitive.lines[0]
            words = f"{line.text} · p. {page_n}"
            primitives.append(
                primitive.model_copy(
                    update={
                        "lines": [
                            TextLine(
                                text=words,
                                width_px=round(
                                    width_px(words, cuts[primitive.cut], primitive.size_px)
                                ),
                            )
                        ]
                    }
                )
            )
        out.append(page.model_copy(update={"primitives": primitives}))
    return out


def move_close(pages: list[Page], more: Page, frame: Frame) -> tuple[list[Page], Page]:
    """Move the edition's one ending to the foot of More.

    The close's other content stays on the end panel; only the printer's mark and the
    forward sentence move. Without them, More is still an ending but does not pretend to
    be the colophon (the owner's Q4: one ending, at the true last page).
    """
    mark: Primitive | None = None
    goodbye: list[Primitive] = []
    for page in pages:
        for primitive in page.primitives:
            words = " ".join(line.text for line in primitive.lines)
            # The tombstone is a drawn rule box (owner ruling, 23 November): its `alt`
            # names the sign. Older plans that set it as text still find their mark here.
            if primitive.alt == END_MARK or words.strip() == END_MARK:
                mark = primitive
            elif words.startswith("See you ") or "The desks open at" in words:
                goodbye.append(primitive)
    if mark is None and not goodbye:
        return pages, more
    marked = {id(primitive) for primitive in ([mark] if mark else []) + goodbye}
    earlier = [
        page.model_copy(
            update={
                "primitives": [p for p in page.primitives if id(p) not in marked],
                "fit": [fit for fit in page.fit if fit.code != "fit.end_field"],
            }
        )
        for page in pages
    ]
    # The end panel measures its mark from the flow's foot, not the paper's edge: the folio
    # lives below that line. Use the same datum or the moved mark lands in the margin.
    foot = frame.height_px - frame.margin_bottom_px - END_FOOT_AIR_PX
    mark_y = foot - (mark.h_px if mark else 0)
    moved: list[Primitive] = []
    if goodbye:
        gap = END_MARK_GAP_PX
        y = mark_y - gap - sum(one.h_px for one in goodbye) - gap * (len(goodbye) - 1)
        for one in goodbye:
            moved.append(one.model_copy(update={"y_px": y}))
            y += one.h_px + gap
    if mark is not None:
        # The mark closes the sentence, not the page: the goodbye sits above it, and the two
        # read as one foot. A lone mark halfway down a field read as a second folio (the
        # owner's fault 7); under the last words of the paper, at their own left edge, it is
        # an end mark.
        left = moved[0].x_px if moved else mark.x_px
        moved.append(mark.model_copy(update={"y_px": mark_y, "x_px": left}))
    content = max((p.y_px + p.h_px for p in more.primitives), default=0)
    field = max(mark_y - content, 0)
    return earlier, more.model_copy(
        update={
            "primitives": [*more.primitives, *moved],
            "fit": [
                *more.fit,
                FitCode(step=5, code="fit.end_field", params={"field_px": field}),
            ],
        }
    )
