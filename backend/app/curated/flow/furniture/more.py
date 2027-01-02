"""More: the last page, one honest sum, and the ending under it.

Numbers come from the ledger; visible values from style data.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.common import FitCode
from app.curated.contracts.editorial import EditorialPlan, LedgerNumber
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.minutes import format_minutes
from app.curated.contracts.page_plan import Page
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from ...runtime import memo as memo_mod
from ..block_parts import Part, copy_part
from ..keyed import Keyed, keyed
from ..measure.block_layout import height_of
from ..more_entries import MoreEntries, MoreEntry
from ..placement_errors import FlowError
from .end import END_FOOT_AIR_PX, END_MARK_GAP_PX, more_coming
from .more_fit import _px_label, _row, _Unit
from .more_paging import _column_height, _held_height, _pour, paginate
from .more_paging import _with_its_row as _with_its_row
from .page_build import Owner, blank, render, written

#: Furniture words; air and group sizes stay style data.
TITLE = "More"
CONTINUED = "continued"


def _number_key(number: LedgerNumber) -> tuple[object, ...]:
    return (
        number.key,
        number.value,
        number.unit,
        number.sitting_minutes,
        number.item_ids,
        number.destination,
    )


def _more_key(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    entries: MoreEntries,
    frame: Frame,
    cuts: Mapping[str, Cut],
    *,
    first: int = 1,
    colophon_page: int = 0,
) -> tuple[object, ...]:
    return (
        id(style),
        id(cuts),
        id(facts),
        id(frame),
        tuple(plan.coming_up),
        tuple((desk.desk_id, desk.name) for desk in plan.desks),
        tuple(
            (
                entry.item_id,
                entry.desk_id,
                entry.source_id,
                entry.title,
                entry.source,
                entry.length.text,
                tuple(_number_key(number) for number in entry.length.numbers),
                entry.reason.kind,
                entry.reason.code,
                tuple(sorted(entry.reason.params.items())),
            )
            for entry in entries.entries
        ),
        tuple(_number_key(number) for number in entries.counts),
        first,
        colophon_page,
    )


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


def more_cue(
    style: Style, frame: Frame, cuts: Mapping[str, Cut], page: int, thin: bool = False
) -> tuple[list[Part], list[Owner]]:
    """One colophon line at More's foot (decision 33)."""
    words = style.labels["more.colophon"]
    parts = render(
        style,
        "more-colophon",
        {"more.colophon": f"{words} · p. {page}" if page else words},
        frame.content_px,
        cuts,
        type_scale=frame.type_scale,
    )
    return parts, [(None, "more:colophon", None) for _ in parts]


def more_thin_note(
    style: Style, frame: Frame, cuts: Mapping[str, Cut], words: str
) -> tuple[Part, ...]:
    """The one honest reason line that gives a thin More its designed foot."""
    return tuple(
        render(
            style,
            "more-thin-note",
            {"more.thin.note": words},
            frame.content_px,
            cuts,
            type_scale=frame.type_scale,
        )
    )


def _build_more_pages(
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
    continued = _continued(style, work, cuts)
    head_top = head.height()
    cont_top = continued.height()
    show_coming = bool(plan.coming_up) and bool(plan.desks)
    coming_parts, coming_owners = (
        more_coming(style, plan, facts, work, cuts) if show_coming else ((), ())
    )
    coming = _Unit(tuple(coming_parts), tuple(coming_owners)) if show_coming else None

    def room_for(head_height: int) -> int:
        return (
            work.height_px
            - work.margin_top_px
            - work.margin_bottom_px
            - head_height
            - _closing_room(work)
            - cue.height()
            - (
                coming.height() + _px_label(style, "more.coming.gap_px")
                if coming is not None
                else 0
            )
            - _px_label(style, "more.colophon.gap_px")
        )

    room = room_for(head_top)
    continued_room = room_for(cont_top)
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
        continued_room -= note.height() + note.lead
    left = _units(style, plan, facts, entries, work, cuts, thin=thin)
    if note is not None:
        left.append(note)
    first_full = work.height_px - work.margin_top_px - work.margin_bottom_px - head_top
    cont_full = work.height_px - work.margin_top_px - work.margin_bottom_px - cont_top
    width = work.columns_px[0] if len(work.columns_px) > 1 else work.content_px
    column_top = cont_top
    kickers: dict[str, _Unit] = {}

    def kicker_of(source: str) -> _Unit:
        if source not in kickers:
            kickers[source] = _continued_kicker(style, source, width, work, cuts)
        return kickers[source]

    planned = paginate(
        left,
        head,
        continued,
        cont_full,
        room,
        len(work.columns_px),
        work.height_px - work.margin_bottom_px - END_FOOT_AIR_PX - work.margin_top_px,
        head_top,
        kicker_of=kicker_of,
        tail_limit=continued_room,
        tail_top=cont_top,
        first_limit=first_full,
        cont_top=cont_top,
    )
    if planned is not None:
        return [
            _page(
                page_head,
                _continued_columns(columns_parts, kicker_of),
                work,
                entries,
                style,
                n=first + index,
                cue=cue if index == len(planned) - 1 else None,
                coming=coming if index == len(planned) - 1 else None,
                column_top=cont_top if index > 0 else head_top,
            )
            for index, (page_head, columns_parts) in enumerate(planned)
        ]
    pages: list[Page] = []
    while left:
        page_head = head if not pages else _continued(style, work, cuts)
        columns_parts, carried = _pour(left, room, len(work.columns_px))
        if not any(columns_parts) or (carried and len(carried) == len(left)):
            full_parts, full_carry = _pour(left, cont_full, len(work.columns_px))
            if full_carry and any(full_parts) and len(full_carry) < len(left):
                columns_parts, carried = full_parts, full_carry
        elif carried:
            full_parts, full_carry = _pour(left, cont_full, len(work.columns_px))
            if full_carry and any(full_parts) and len(full_carry) < len(carried):
                columns_parts, carried = full_parts, full_carry
        if not any(columns_parts) or (carried and len(carried) == len(left)):
            unit = left[0]
            item = _unit_identity(unit, left[1:])
            need = unit.height() + _held_height(left[1:], unit.hold if unit.starts else 0)
            raise FlowError(
                f"nothing fits More page {first + len(pages)}: row {item} needs {need}px, "
                f"column has {cont_full}px"
            )
        left = carried
        pages.append(
            _page(
                page_head,
                _continued_columns(columns_parts, kicker_of),
                work,
                entries,
                style,
                n=first + len(pages),
                cue=cue if not left else None,
                coming=coming if not left else None,
                column_top=column_top,
            )
        )
    return pages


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
    memo = memo_mod.active()
    key = (
        _more_key(
            style,
            plan,
            facts,
            entries,
            frame,
            cuts,
            first=first,
            colophon_page=colophon_page,
        )
        if memo is not None
        else None
    )
    if memo is not None and key is not None:
        remembered = memo.more.get(key)
        if (
            remembered is not None
            and remembered[0] is style
            and remembered[1] is cuts
            and remembered[2] is facts
            and remembered[3] is frame
        ):
            memo.more.move_to_end(key)
            memo.hits["more"] += 1
            return list(remembered[4])
    pages = _build_more_pages(
        style, plan, facts, entries, frame, cuts, first=first, colophon_page=colophon_page
    )
    if memo is not None and key is not None:
        memo.misses["more"] += 1
        memo.remember_more(
            key,
            (style, cuts, facts, frame, tuple(pages)),
            memo_mod.pages_bytes(pages),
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


def _continued_kicker(
    style: Style, source: str, width: int, frame: Frame, cuts: Mapping[str, Cut]
) -> _Unit:
    values = {"source.name": source, "source.count": CONTINUED}
    parts = render(
        style,
        "more-source-continued",
        values,
        width,
        cuts,
        type_scale=frame.type_scale,
    )
    return _Unit(tuple(parts), tuple(blank(parts)), starts=True)


def _continued_columns(
    columns: list[list[_Unit]], kicker_of: Callable[[str], _Unit]
) -> list[list[_Unit]]:
    out: list[list[_Unit]] = []
    for column in columns:
        if column and not column[0].starts and column[0].source:
            column = [kicker_of(column[0].source), *column]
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
        parts.extend(copy_part(part, y_px=part.y_px + y) for part in unit.parts)
        owners.extend(unit.owners)
        y += unit.height() + (unit.lead if at + 1 < len(units) else 0)
    return parts, owners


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
    column_top: int | None = None,
) -> Page:
    width = frame.columns_px[0] if len(frame.columns_px) > 1 else frame.content_px
    gutter = frame.gutter_px if len(frame.columns_px) > 1 else 0
    parts: list[Part] = list(head.parts)
    owners: list[Owner] = list(head.owners)
    top = height_of(list(head.parts)) if column_top is None else column_top
    for side, units in enumerate(columns):
        column, column_owners = _written(units)
        parts.extend(
            copy_part(part, x_px=part.x_px + side * (width + gutter), y_px=part.y_px + top)
            for part in column
        )
        owners.extend(column_owners)
    base = top + max((_column_height(column) for column in columns), default=0)
    if coming is not None:
        come_y = base + _px_label(style, "more.coming.gap_px")
        parts.extend(copy_part(part, y_px=part.y_px + come_y) for part in coming.parts)
        owners.extend(coming.owners)
        base = come_y + coming.height()
    if cue is not None:
        parts.extend(
            copy_part(part, y_px=part.y_px + base + _px_label(style, "more.colophon.gap_px"))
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
