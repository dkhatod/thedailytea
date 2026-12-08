"""More: the last page, one honest sum, and the ending under it.

Numbers come from the ledger; visible values from style data.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace

from app.curated.contracts.common import FitCode, Reason
from app.curated.contracts.editorial import EditorialPlan, LedgerNumber
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.minutes import format_minutes
from app.curated.contracts.page_plan import Page, Primitive, TextLine
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut, break_lines, width_px

from ..block_layout import height_of
from ..blocks import Part
from ..keyed import Keyed, keyed
from ..more_entries import MoreEntries, MoreEntry
from ..picture_moves import picture_treatment
from .end import (
    END_FOOT_AIR_PX,
    END_MARK,
    END_MARK_GAP_PX,
    closed_slack,
    more_coming,
    more_cue,
    more_thin_note,
)
from .page import Owner, blank, render, written

#: Furniture words; air and group sizes stay style data.
TITLE = "More"
CONTINUED = "continued"


@dataclass(frozen=True)
class _Unit:
    """One measured part of the back page: a head, a kicker or a row, and who it names."""

    parts: tuple[Part, ...]
    owners: tuple[Owner, ...]
    starts: bool = False  # a desk or source head: never the last thing in a column
    source: str = ""  # the source a row belongs to, for the `continued` kicker
    hold: int = 0  # how many following rows must stay with this head in one column
    lead: int = 0  # air after this unit's rule, before the next unit in the column

    def height(self) -> int:
        return height_of(list(self.parts))


def _column_height(units: Sequence[_Unit]) -> int:
    """A column's used height: the units' measured heights and the leads between them."""
    return sum(unit.height() for unit in units) + sum(unit.lead for unit in units[:-1])


def _px_label(style: Style, key: str) -> int:
    """A whole-pixel value the style states in words."""
    return int(style.labels[key])


def _lead(style: Style, *, thin: bool) -> int:
    key = "more.thin.lead_px" if thin else "more.row.lead_px"
    return _px_label(style, key)


def _monument(entries: MoreEntries) -> Keyed:
    """Distinct priced minute numbers on the lines that print."""
    priced: dict[str, LedgerNumber] = {}
    for entry in entries.entries:
        if entry.reason.code == "more.grouped_source":
            continue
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
    coming_parts, coming_owners = (
        more_coming(style, plan, facts, work, cuts) if plan.coming_up else ((), ())
    )
    coming = _Unit(tuple(coming_parts), tuple(coming_owners)) if plan.coming_up else None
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
    full_room = room + _closing_room(work)
    pages: list[Page] = []
    while left:
        page_head = head if not pages else _continued(style, work, cuts)
        columns_parts, carried = _pour(left, room, len(work.columns_px))
        if carried:
            full_parts, full_carry = _pour(left, full_room, len(work.columns_px))
            if full_carry:
                columns_parts, carried = full_parts, full_carry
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
                numbered = entry.reason.code != "more.grouped_source"
                if numbered:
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
                        number=number if numbered else 0,
                        thin=thin,
                        numbered=numbered,
                    )
                )
    for index, unit in enumerate(out[1:], 1):
        if unit.starts:
            out[index - 1] = replace(out[index - 1], lead=_px_label(style, "more.head.above_px"))
    return out


def _row(
    style: Style,
    facts: Mapping[str, ItemFacts],
    entry: MoreEntry,
    desk_id: str,
    frame: Frame,
    cuts: Mapping[str, Cut],
    width: int,
    *,
    number: int,
    thin: bool,
    numbered: bool,
) -> _Unit:
    """One line, its minutes when stated, and its own ordinal when it is an item line."""
    owner: Owner = (entry.item_id, f"more:desk:{desk_id}", None)
    if not numbered:

        def note(words: str) -> list[Part]:
            return render(
                style,
                "more-group-note",
                {"item.title": words},
                width,
                cuts,
                item=facts.get(entry.item_id),
                type_scale=frame.type_scale,
            )

        parts = _within_cap(style, note(entry.title), entry.title, redraw=note)
        return _Unit(tuple(parts), tuple([owner] * len(parts)), source=entry.source)
    length = entry.length or Keyed(style.labels["more.no_length"])
    minutes = [number.value for number in entry.length.numbers if number.unit == "minutes"]
    # **A figure pops in the rundown** (owner, 3 December 2026; `Style.figure.pops_rundown`).
    # The back list is the paper's longest dwell and the place its best art used to lose to a
    # hairline: an entry whose measured matte cuts one subject prints the figure beside its row.
    # Everything else prints the rows it always printed, so a day with no figure reads the same.
    pops = False
    if not thin and style.figure.pops_rundown:
        entry_facts = facts.get(entry.item_id)
        pops = (
            entry_facts is not None
            and picture_treatment(style, entry_facts)[0] != "column"
            # **A figure prints only on an address we can serve unchanged.** A host that is asked
            # for a width answers at a rebuilt address, and a route that cannot prove that address
            # draws a dashed `NO PICTURE` (a reader's page, 3 Dec 2026: two such boxes in More).
            # An address the plan prints as stated is one the page already serves, so a figure
            # waits for the host's width rules to be provable rather than risk an empty box.
            and not _resized(entry_facts.picture.url if entry_facts.picture else None)
        )
    block = "more-row-figure" if pops else "more-row-thin" if thin else "more-row"
    if not thin and minutes:
        large = _px_label(style, "more.tier.large")
        mid = _px_label(style, "more.tier.mid")
        if max(minutes) >= large:
            block = "more-row-large"
        elif max(minutes) >= mid:
            block = "more-row-mid"
    values = {
        "item.title": entry.title,
        "item.length": length,
        "item.source": entry.source,
        "source.name": entry.source,
        "more.row_number": style.labels["more.row_number"].format(n=number),
    }
    parts = render(
        style,
        block,
        values,
        width,
        cuts,
        item=facts.get(entry.item_id),
        type_scale=frame.type_scale,
    )
    if pops:
        # **A figure may not take the words' measure** (ADR-0121, from the head to the cell and
        # now to the row). The block lays the picture beside the title; when that leaves the
        # title under the measure a wrapped title needs, the row prints as a row and the figure
        # waits for a page with room. Measured, never assumed: the block is rendered once and
        # the widths it produced decide.
        floor = int(style.labels.get("more.row.min_title_px", "0") or 0)
        # The measure is the one the reader reads: a wrapped title *or* a wrapped brief that
        # would set three lines or more in a cell narrower than the floor. A one-line value
        # beside a figure ("4 min") is a table's answer and is never the constraint.
        wrapped = [
            part
            for part in parts
            if part.type == "text"
            and part.role in ("body", "title", "deck")
            and part.line_px > 0
            and part.height_px / part.line_px >= 3
        ]
        title_px = min((part.w_px for part in wrapped), default=10_000)
        if wrapped and title_px < floor:
            block = "more-row"
            parts = render(
                style,
                block,
                values,
                width,
                cuts,
                item=facts.get(entry.item_id),
                type_scale=frame.type_scale,
            )
            narrow = Reason(
                kind="layout",
                code="more.figure_narrow",
                params={"title_px": title_px, "floor_px": floor},
            )
            parts = [replace(part, finding=narrow) if part in wrapped else part for part in parts]

    def draw(words: str) -> list[Part]:
        return render(
            style,
            block,
            {**values, "item.title": words},
            width,
            cuts,
            item=facts.get(entry.item_id),
            type_scale=frame.type_scale,
        )

    parts = _within_cap(style, parts, entry.title, redraw=draw)
    parts = [
        replace(part, badge=None, play=False) if part.type == "picture" else part for part in parts
    ]
    number_parts, body_parts = parts[:1], parts[1:]
    return _Unit(
        (*tuple(number_parts), *tuple(body_parts)),
        (
            *[(entry.item_id, f"more:number:{desk_id}:{entry.item_id}", None)] * len(number_parts),
            *([owner] * len(body_parts)),
        ),
        source=entry.source,
        lead=_lead(style, thin=thin),
    )


def _tallest(parts: Sequence[Part]) -> int:
    """The most lines any one text in the block takes."""
    return max((len(part.lines) for part in parts if part.type == "text"), default=0)


def _within_cap(
    style: Style,
    parts: list[Part],
    title: str,
    *,
    redraw: Callable[[str], list[Part]],
) -> list[Part]:
    """The row's words within the line cap the style states, or the row as it stands.

    A back-list row is one line of a list, so its title takes the lines a list line takes
    (`more.row.title_max_lines`, 4). A title that needs more prints the most words that keep
    the cap, then an ellipsis, which the critic already reports as `fitted.ellipsis`
    ("TITLES CUT") and the colophon explains; the row states no second reason for the same
    fact.

    The cap grew from the material, not the other way about: across 30 captured days the
    tallest real title needs four phone lines (10 of 10,177 titles, one event listing; none
    needs five), so no captured row is shortened. It is a guard against a title no paper sets
    as a list line — an 80-word one is 27 lines — and never an editorial measure.
    """
    cap = int(style.labels.get("more.row.title_max_lines", "0") or 0)
    if not cap or _tallest(parts) <= cap:
        return parts
    words = title.split()
    best: list[Part] | None = None
    low, high = 1, len(words) - 1
    while low <= high:
        middle = (low + high) // 2
        trial = redraw(" ".join(words[:middle]) + "\u2026")
        if _tallest(trial) <= cap:
            best, low = trial, middle + 1
        else:
            high = middle - 1
    # With no whole word that fits, the row prints as it stands: the critic's `frame.outside`
    # is the honest report, and a row without its title would name no item.
    return parts if best is None else best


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
    return out, left


def _take(units: list[_Unit], per_column: int) -> list[_Unit]:
    """As many units as fit one column, never ending the column on a head."""
    taken: list[_Unit] = []
    height = 0
    while taken or units:
        if not units:
            break
        before = taken[-1].lead if taken else 0
        held = units[0].lead + _held_height(units[1:], units[0].hold) if units[0].starts else 0
        needed = before + units[0].height() + held
        if height + needed > per_column and taken:
            break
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
            # The reference goes on the cue's own text, broken again at the width it prints
            # in: a phone wraps the cue, and reading only its first line dropped the rest.
            cut, size = cuts[primitive.cut], primitive.size_px
            words = " ".join(line.text for line in primitive.lines) + f" · p. {page_n}"
            lines = [
                TextLine(text=one.text, width_px=round(width_px(one.text, cut, size)))
                for one in break_lines(
                    words, cut, size, primitive.w_px, tracking_px=primitive.tracking_px or 0.0
                )
            ]
            primitives.append(
                primitive.model_copy(
                    update={
                        "lines": lines,
                        "h_px": int(primitive.line_px or 0) * len(lines) or primitive.h_px,
                    }
                )
            )
        out.append(page.model_copy(update={"primitives": primitives}))
    return out


def move_close(pages: list[Page], more: Page, frame: Frame) -> tuple[list[Page], Page]:
    """Move mark and goodbye to More; leave the colophon's other content on the end panel."""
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
    # The mark's datum is the flow's foot, not the paper edge; the folio lives below it.
    foot = frame.height_px - frame.margin_bottom_px - END_FOOT_AIR_PX
    mark_y = foot - (mark.h_px if mark else 0)
    moved: list[Primitive] = []
    if goodbye:
        y = mark_y - END_MARK_GAP_PX * len(goodbye) - sum(one.h_px for one in goodbye)
        for one in goodbye:
            moved.append(one.model_copy(update={"y_px": y}))
            y += one.h_px + END_MARK_GAP_PX
    if mark is not None:
        # The mark closes the sentence, not the page: the goodbye sits above it and the two read
        # as one foot. A lone mark halfway down a field read as a second folio (owner fault 7);
        # under the last words of the paper, at their own left edge, it is an end mark.
        left = moved[0].x_px if moved else mark.x_px
        moved.append(mark.model_copy(update={"y_px": mark_y, "x_px": left}))
    closed = [*more.primitives, *moved]
    field = max(mark_y - max((p.y_px + p.h_px for p in more.primitives), default=0), 0)
    return earlier, more.model_copy(
        update={
            "primitives": closed,
            "slack_px": closed_slack(closed, frame),
            "fit": [
                *more.fit,
                FitCode(step=5, code="fit.end_field", params={"field_px": field}),
            ],
        }
    )


def _resized(url: str | None) -> bool:
    """Whether a host was asked for a width, so the printed address is not the stated one."""
    if not url:
        return True
    return "w_" in url or "w=" in url
