"""More: the last page, one honest sum, and the ending under it.

Numbers come from the ledger; visible values from style data.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.common import FitCode
from app.curated.contracts.editorial import EditorialPlan, LedgerNumber
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.minutes import format_minutes
from app.curated.contracts.page_plan import Page
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ..block_parts import Part
from ..keyed import Keyed, keyed
from ..measure.block_layout import height_of
from ..more_entries import MoreEntries, MoreEntry
from ..placement_errors import FlowError
from .end import (
    END_FOOT_AIR_PX,
    END_MARK_GAP_PX,
    more_coming,
    more_cue,
    more_thin_note,
)
from .more_fit import _px_label, _row, _Unit
from .page_build import Owner, blank, render, written

#: Furniture words; air and group sizes stay style data.
TITLE = "More"
CONTINUED = "continued"


def _column_height(units: Sequence[_Unit]) -> int:
    """A column's used height: the units' measured heights and the leads between them."""
    return sum(unit.height() for unit in units) + sum(unit.lead for unit in units[:-1])


def _monument(entries: MoreEntries) -> Keyed:
    """Distinct priced minute numbers on the lines that print."""
    priced: dict[str, LedgerNumber] = {}
    for entry in entries.entries:
        for number in entry.length.numbers:
            if number.unit == "minutes":
                priced.setdefault(number.key, number)
    if not priced:
        return Keyed("")
    words = format_minutes(sum(number.value for number in priced.values()))
    return Keyed(words, tuple(priced.values())) if words else Keyed("")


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
    """The back page and its continuation; a day that owes nothing prints nothing."""
    if entries.is_empty():
        return []
    thin = len(entries.entries) <= _px_label(style, "more.thin.max_rows") and not _monument(entries)
    work = (
        frame.model_copy(update={"columns_px": [frame.content_px], "gutter_px": 0})
        if thin
        else frame
    )
    head = _head(style, entries, work, cuts)
    cue_parts, cue_owners = more_cue(style, work, cuts, colophon_page, thin=thin)
    cue = _Unit(tuple(cue_parts), tuple(cue_owners))
    show_coming = bool(plan.coming_up) and bool(plan.desks)
    coming_parts, coming_owners = (
        more_coming(style, plan, facts, work, cuts) if show_coming else ((), ())
    )
    coming = _Unit(tuple(coming_parts), tuple(coming_owners)) if show_coming else None
    room = (
        work.height_px
        - work.margin_top_px
        - work.margin_bottom_px
        - head.height()
        - _closing_room(work)
        - cue.height()
        - (coming.height() + _px_label(style, "more.coming.gap_px") if coming is not None else 0)
        - _px_label(style, "more.colophon.gap_px")
    )
    why = next(
        (
            entry.reason.params.get("why")
            for entry in entries.entries
            if entry.reason.code == "more.to_more"
            and f"more.note.{entry.reason.params.get('why')}" in style.labels
        ),
        "",
    )
    note_words = style.labels.get(f"more.note.{why}", "")
    note_parts = more_thin_note(style, work, cuts, note_words) if thin and note_words else ()
    note = (
        _Unit(
            note_parts,
            ((None, "more:note", None),) * len(note_parts),
            lead=_px_label(style, "more.thin.note_gap_px"),
        )
        if thin and note_words
        else None
    )
    if note is not None:
        room -= note.height() + note.lead
    left = _units(style, plan, facts, entries, work, cuts, thin=thin)
    if note is not None:
        left.append(note)
    continued = _continued(style, work, cuts)
    full_room = (
        work.height_px
        - work.margin_top_px
        - work.margin_bottom_px
        - max(head.height(), continued.height())
    )
    pages: list[Page] = []
    while left:
        page_head = head if not pages else _continued(style, work, cuts)
        columns_parts, carried = _pour(left, room, len(work.columns_px))
        if not any(columns_parts) or (carried and len(carried) == len(left)):
            full_parts, full_carry = _pour(left, full_room, len(work.columns_px))
            if full_carry and any(full_parts) and len(full_carry) < len(left):
                columns_parts, carried = full_parts, full_carry
        elif carried:
            full_parts, full_carry = _pour(left, full_room, len(work.columns_px))
            if full_carry and any(full_parts) and len(full_carry) < len(carried):
                columns_parts, carried = full_parts, full_carry
        if not any(columns_parts) or (carried and len(carried) == len(left)):
            unit = left[0]
            item = _unit_identity(unit, left[1:])
            need = unit.height() + _held_height(left[1:], unit.hold if unit.starts else 0)
            raise FlowError(
                f"nothing fits More page {first + len(pages)}: row {item} needs {need}px, "
                f"column has {full_room}px"
            )
        left = carried
        pages.append(
            _page(
                page_head,
                _continued_columns(style, columns_parts, work, cuts),
                work,
                entries,
                style,
                n=first + len(pages),
                cue=cue if not left else None,
                coming=coming if not left else None,
            )
        )
    return pages


def _head(style: Style, entries: MoreEntries, frame: Frame, cuts: Mapping[str, Cut]) -> _Unit:
    """`More`, one monument and its words, and one sentence of counts."""
    monument = _monument(entries)
    by_key = {number.key: number for number in entries.counts}
    words = style.labels["more.figure.words"]
    for name, key in (
        ("items", "more.items"),
        ("sources", "more.sources"),
        ("desks", "more.desks"),
    ):
        words = words.replace("{" + name + "}", _tally(int(by_key[key].value), name[:-1]))
    figure = Keyed(
        " ".join(words.split()),
        tuple(by_key[key] for key in ("more.items", "more.sources", "more.desks")),
    )
    parts = render(
        style,
        "more-head",
        {
            "more.figure": figure,
            "more.monument": monument,
            "more.monument.words": style.labels["more.monument.words"] if monument else "",
        },
        frame.content_px,
        cuts,
        type_scale=frame.type_scale,
    )
    return _Unit(tuple(parts), tuple((None, "more:head", None) for _ in parts))


def _continued(style: Style, frame: Frame, cuts: Mapping[str, Cut]) -> _Unit:
    parts = render(
        style,
        "more-head",
        {"more.figure": CONTINUED, "more.monument": "", "more.monument.words": ""},
        frame.content_px,
        cuts,
        type_scale=frame.type_scale,
    )
    return _Unit(tuple(parts), tuple((None, "more:head", None) for _ in parts))


def _units(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    entries: MoreEntries,
    frame: Frame,
    cuts: Mapping[str, Cut],
    *,
    thin: bool = False,
) -> list[_Unit]:
    """Every unit the page can print: desk head, source head, then numbered lines."""
    width = frame.columns_px[0] if len(frame.columns_px) > 1 else frame.content_px
    scale = frame.type_scale
    out: list[_Unit] = []
    number = 0
    for desk_id, rows in entries.by_desk().items():
        count = _count(entries, f"more.desk.{desk_id}")
        parts = render(
            style,
            "more-desk",
            {
                "desk.name": _desk_name(plan, desk_id),
                "desk.count": keyed(count, str(int(count.value)) if count else str(len(rows))),
            },
            width,
            cuts,
            type_scale=scale,
        )
        out.append(
            _Unit(
                tuple(parts),
                tuple(blank(parts)),
                starts=True,
                hold=1,
                lead=_px_label(style, "more.head.lead_px"),
            )
        )
        for group in _by_source(rows):
            label = group[0].source
            if label:
                kicker = render(
                    style,
                    "more-source",
                    {
                        "source.name": label,
                        "source.count": "" if len(group) == len(rows) else str(len(group)),
                    },
                    width,
                    cuts,
                    type_scale=scale,
                )
                out.append(
                    _Unit(
                        tuple(kicker),
                        tuple(blank(kicker)),
                        starts=True,
                        source=label,
                        hold=1,
                        lead=_px_label(style, "more.head.lead_px"),
                    )
                )
            for entry in group:
                number += 1
                out.append(
                    _row(
                        style,
                        facts,
                        entry,
                        desk_id,
                        frame,
                        cuts,
                        width,
                        number=number,
                        thin=thin,
                    )
                )
    for index, unit in enumerate(out[1:], 1):
        if unit.starts:
            out[index - 1] = replace(out[index - 1], lead=_px_label(style, "more.head.above_px"))
    return out


def _unit_identity(unit: _Unit, following: Sequence[_Unit] = ()) -> str:
    for owner in unit.owners:
        if owner[0]:
            return str(owner[0])
    for other in following:
        if other.starts:
            continue
        for owner in other.owners:
            if owner[0]:
                return str(owner[0])
    return unit.source or "furniture"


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
    return out, left


def _take(units: list[_Unit], per_column: int) -> list[_Unit]:
    """As many units as fit one column, never ending the column on a head."""
    taken: list[_Unit] = []
    height = 0
    while units:
        before = taken[-1].lead if taken else 0
        held = units[0].lead + _held_height(units[1:], units[0].hold) if units[0].starts else 0
        needed = before + units[0].height() + held
        if height + needed > per_column:
            if taken:
                break
            return []
        height += before + units[0].height()
        taken.append(units.pop(0))
    return _with_its_row(taken, units)


def _with_its_row(taken: list[_Unit], left: list[_Unit]) -> list[_Unit]:
    """Keep a head with its rows; never split a short group."""
    while taken and taken[-1].starts:
        heads: list[_Unit] = []
        while taken and taken[-1].starts:
            heads.insert(0, taken.pop())
        needed = heads[-1].hold if heads else 0
        rows: list[_Unit] = []
        while left and (left[0].starts or len(rows) < needed):
            unit = left.pop(0)
            (rows if not unit.starts else heads).append(unit)
            if rows and len(rows) >= needed:
                break
        taken.extend([*heads, *rows])
        break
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
            column = [
                _Unit(
                    tuple(parts),
                    tuple(blank(parts)),
                    starts=True,
                    lead=_px_label(style, "more.head.lead_px"),
                ),
                *column,
            ]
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


def _held_height(units: list[_Unit], count: int) -> int:
    """The measured height of the rows a head must keep beside it."""
    rows = [unit for unit in units if not unit.starts][:count]
    return sum(unit.height() + unit.lead for unit in rows[:-1]) + sum(
        unit.height() for unit in rows
    )


def _page(
    head: _Unit,
    columns: list[list[_Unit]],
    frame: Frame,
    entries: MoreEntries,
    style: Style,
    *,
    n: int,
    cue: _Unit | None = None,
    coming: _Unit | None = None,
) -> Page:
    """The page record: its rows, its ids, its fit code and the room it left at the foot."""
    width = frame.columns_px[0] if len(frame.columns_px) > 1 else frame.content_px
    gutter = frame.gutter_px if len(frame.columns_px) > 1 else 0
    parts: list[Part] = list(head.parts)
    owners: list[Owner] = list(head.owners)
    # The head's measured height is the columns' datum: no overlap with the page name.
    top = height_of(list(head.parts))
    for side, units in enumerate(columns):
        column, column_owners = _written(units)
        parts.extend(
            replace(part, x_px=part.x_px + side * (width + gutter), y_px=part.y_px + top)
            for part in column
        )
        owners.extend(column_owners)
    base = top + max((_column_height(column) for column in columns), default=0)
    if coming is not None:
        come_y = base + _px_label(style, "more.coming.gap_px")
        parts.extend(replace(part, y_px=part.y_px + come_y) for part in coming.parts)
        owners.extend(coming.owners)
        base = come_y + coming.height()
    if cue is not None:
        parts.extend(
            replace(part, y_px=part.y_px + base + _px_label(style, "more.colophon.gap_px"))
            for part in cue.parts
        )
        owners.extend(cue.owners)
    primitives, deepest = written(parts, frame, owners=owners)
    # One row prints several parts; the page names the item once, in reading order.
    ids = list(dict.fromkeys(one for one in (p.item_id for p in primitives) if one))
    return Page(
        n=n,
        role="body",
        section="more",
        stock=False,
        slack_px=max(frame.height_px - frame.margin_bottom_px - END_FOOT_AIR_PX - deepest, 0),
        primitives=primitives,
        fit=[FitCode(step=5, code="fit.more_last_page", params={"rows": len(ids)})],
        reasons=entries.continuations(ids),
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


def _tally(count: int, noun: str) -> str:
    """A number and its noun, agreeing: one item, two items (never `1 items`)."""
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"
