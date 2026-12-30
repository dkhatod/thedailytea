"""The colophon: the paper's last page, composed from its own record.

A magazine's back page and a book's colophon do one thing: they let a reader audit the
paper in their hands. Every row here is measured from the style, poured into the frame's
columns by the same rule as any other page, and written by the same writer. The record
comes from `colophon_facts`; nothing in this module decides what is true.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from urllib.parse import quote

from app.curated.contracts.beat import BeatStyle
from app.curated.contracts.common import FitCode, Reason
from app.curated.contracts.editorial import EditorialPlan, LedgerNumber
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_geometry import flow_foot
from app.curated.contracts.page_plan import Page, Primitive
from app.curated.contracts.style import Frame, Style, TypeScale
from app.curated.typeset import Cut

from ..block_parts import Part
from ..colophon_facts import ColophonBar, ColophonChart, ColophonFacts, ColophonInk, colophon_facts
from ..keyed import Keyed
from ..measure.block_layout import height_of
from .imposition import imposition
from .page_build import Owner, render, written

#: The page's own name and the group prefix of its furniture.
SECTION = "colophon"


@dataclass(frozen=True)
class _Unit:
    """One measured block of the page: a section head holds the next row with it."""

    parts: tuple[Part, ...]
    group: str
    starts: bool = False

    def height(self) -> int:
        return height_of(list(self.parts))


def colophon_pages(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    frame: Frame,
    cuts: Mapping[str, Cut],
    *,
    findings: Sequence[Reason],
    accents: Sequence[tuple[int, Reason]] = (),
    inks: Sequence[ColophonInk] = (),
    desk_pages: Sequence[tuple[str, int]] = (),
    pictures: int | None = None,
    ink: str = "",
    paper_ink: str = "",
    printed: frozenset[str] | set[str],
    more_page: int,
    first: int,
) -> tuple[list[Page], tuple[LedgerNumber, ...]]:
    """The last page, its continuation when the record will not fit, and its figures.

    The record states the number of pages the paper has, so the units are measured at a
    first estimate and then written at their true count. The estimate settles in one step:
    a page count's extra digit does not change whether the record takes one page or two.
    The figures come back with the pages: the caller puts them in the edition's ledger, so
    every count the page prints carries its key (ADR-0088 amendment 10 §1).
    """
    pages: list[Page] = []
    record: ColophonFacts | None = None
    for estimate in range(first, first + 9):
        record = colophon_facts(
            style,
            plan,
            facts,
            printed=printed,
            findings=findings,
            accents=accents,
            inks=inks,
            desk_pages=desk_pages,
            pictures=pictures,
            ink=ink,
            paper_ink=paper_ink,
            page_count=estimate,
            more_page=more_page,
        )
        # The reader meets the record in the reference's order: the page's own name, then the
        # two charts with the sentence that reads each, then the making-of (D138).
        head, all_units = _units(style, record, frame, cuts, continued=False)
        above, drop = _above(style, frame, record, cuts, head)
        written_pages: list[Page] = []
        offset = 0
        while True:
            pending = all_units[offset:]
            page, left = _page(
                style,
                frame,
                head,
                pending,
                first=first + len(written_pages),
                above=above if not written_pages else (),
                pour_top=frame.margin_top_px + (drop if not written_pages else head.height()),
            )
            written_pages.append(page)
            if not left:
                break
            offset += len(pending) - len(left)
            head, _ = _units(style, record, frame, cuts, continued=True)
        pages = written_pages
        if first + len(pages) - 1 == estimate:
            known = {one.page_n for one in record.inks}
            extra = tuple(
                ColophonInk(page_n=page.n, ink=ink) for page in pages if page.n not in known
            )
            closing = replace(record, inks=(*record.inks, *extra)) if extra else record
            pages[-1] = _closed(style, frame, closing, cuts, pages[-1])
            return pages, record.numbers()
    return pages, record.numbers() if record is not None else ()


def _closed(
    style: Style, frame: Frame, record: ColophonFacts, cuts: Mapping[str, Cut], page: Page
) -> Page:
    """The record's last page, with the press sheet at its foot when the page has the room.

    The plate asks for the free room under the record (`beat.closing_plate_*`); a page the
    record fills is returned as it was. The sentence that reads the sheet sits under it, the
    way every chart's sentence does, and the page states the choice (`fit.colophon_sheet`).
    """
    beat = style.beat or BeatStyle()
    foot = frame.height_px - frame.margin_bottom_px - COLOPHON_FOOT_AIR_PX
    parts = render(
        style,
        CHART_NOTE_BLOCK,
        {"colophon.note": style.labels["colophon.imposition"]},
        frame.content_px,
        cuts,
        type_scale=frame.type_scale,
    )
    note, note_foot = written(
        parts, frame, owners=[(None, f"{SECTION}:imposition", None)] * len(parts), top_px=0
    )
    room = page.slack_px - COLOPHON_FOOT_AIR_PX - note_foot - CHART_NOTE_AIR_PX
    sheet = imposition(frame, record.inks, beat, room_px=room)
    if sheet is None:
        return page
    deepest = max(
        (one.y_px + one.h_px for one in page.primitives if one.role not in ("folio", "masthead")),
        default=frame.margin_top_px,
    )
    block = sheet.h_px + CHART_NOTE_AIR_PX + note_foot
    free = max(0, foot - deepest - block)
    top = deepest + free // 2
    marks = [
        sheet.model_copy(update={"y_px": top}),
        *(
            one.model_copy(update={"y_px": one.y_px + top + sheet.h_px + CHART_NOTE_AIR_PX})
            for one in note
        ),
    ]
    field_px = max(COLOPHON_FOOT_AIR_PX, flow_foot(frame) - (top + block))
    fit = [
        *(
            move.model_copy(update={"params": {**move.params, "field_px": field_px}})
            if move.code == "fit.colophon_page"
            else move
            for move in page.fit
        ),
        FitCode(
            step=5,
            code="fit.colophon_sheet",
            params={"tiles": len(record.inks), "tile_px": sheet.h_px},
        ),
    ]
    return page.model_copy(
        update={
            "primitives": [*page.primitives, *marks],
            "fit": fit,
            "slack_px": field_px,
        }
    )


def _units(
    style: Style,
    record: ColophonFacts,
    frame: Frame,
    cuts: Mapping[str, Cut],
    *,
    continued: bool,
    drop_px: int = 0,
) -> tuple[_Unit, list[_Unit]]:
    """The head, then the record's measured blocks in the mockup's reading order."""
    width = frame.columns_px[0] if len(frame.columns_px) > 1 else frame.content_px
    scale = frame.type_scale
    title = style.labels["colophon.continued"] if continued else record.title
    day = "" if continued else record.day_label
    # The page's name is the page's own: it is set at the content's width, so the title's rule
    # runs the full measure like the press sheet below it, and the record's blocks keep the
    # column measure they pour into.
    head_parts = render(
        style,
        "colophon-head",
        {"colophon.title": title, "edition.label": day},
        frame.content_px,
        cuts,
        type_scale=scale,
    )
    if drop_px:
        head_parts = tuple(replace(part, y_px=part.y_px + drop_px) for part in head_parts)
    head = _Unit(tuple(head_parts), "colophon:head")
    units: list[_Unit] = []
    if not continued:
        # The record's own opening: the page says its name and shows its charts above, then
        # this sentence says what the reader is looking at — the deck of a back page (D138).
        units.append(
            _unit(
                style,
                "colophon-lede",
                {"colophon.lead": record.lead},
                width,
                cuts,
                scale,
                "colophon:lead",
            )
        )
    reasons = tuple(
        _unit(
            style,
            "colophon-reason",
            {
                "reason.name": row.name,
                "reason.sentence": Keyed(row.sentence, row.numbers),
            },
            width,
            cuts,
            scale,
            "colophon:why",
        )
        for row in record.reasons
    )
    # The making-of's bands, in the reference's order (D138): what the paper printed, the
    # choices that made it yours, the numbers, then every page that left the house colour.
    # A chart's own sentence is printed beside the chart (`_above`), never in a band below it.
    for section, rows, note in (
        ("numbers", (), ""),
        ("paper", record.paper, record.minutes_note),
        ("settings", record.settings, record.memory_note),
        ("why", (), ""),
        ("colours", record.accents, record.silent_note),
        ("sources", record.sources, record.quiet_note),
    ):
        if section != "why" and not rows and not note and section != "numbers":
            continue  # a band with nothing to state prints no head and no air
        units.append(
            _unit(
                style,
                "colophon-section",
                {"section.name": style.labels[f"colophon.{section}"]},
                width,
                cuts,
                scale,
                f"colophon:{section}",
                starts=True,
            )
        )
        if section == "why":
            units.extend(reasons)
        if section == "numbers":
            # The paper's shape and its figures, shown rather than listed (D138): a reader sees
            # where the pages went before reading a row.
            units.append(
                _unit(
                    style,
                    "colophon-stats",
                    {
                        f"stat.{word}.figure": stat.figure
                        for word, stat in zip(
                            ("one", "two", "three", "four"), record.stats, strict=False
                        )
                    }
                    | {
                        f"stat.{word}.caption": stat.caption
                        for word, stat in zip(
                            ("one", "two", "three", "four"), record.stats, strict=False
                        )
                    },
                    width,
                    cuts,
                    scale,
                    "colophon:numbers",
                )
            )
        for row in rows:
            units.append(
                _unit(
                    style,
                    "colophon-rule-row",
                    {
                        "row.label": row.label,
                        "row.value": Keyed(row.value, row.numbers),
                    },
                    width,
                    cuts,
                    scale,
                    f"colophon:{section}",
                )
            )
        if note:
            units.append(
                _unit(
                    style,
                    "colophon-note",
                    {"colophon.note": note},
                    width,
                    cuts,
                    scale,
                    f"colophon:{section}:note",
                )
            )
    units.append(
        _unit(
            style,
            "colophon-section",
            {"section.name": style.labels["colophon.owners"]},
            width,
            cuts,
            scale,
            "colophon:owners",
            starts=True,
        )
    )
    for owner, did in record.owners:
        units.append(
            _unit(
                style,
                "colophon-chain",
                {"chain.owner": owner, "chain.did": did},
                width,
                cuts,
                scale,
                "colophon:owners",
            )
        )
    units.append(
        _unit(
            style,
            "colophon-back",
            {"colophon.back": record.back},
            width,
            cuts,
            scale,
            "colophon:back",
        )
    )
    return head, units


def _unit(
    style: Style,
    block: str,
    values: Mapping[str, str | Keyed],
    width: int,
    cuts: Mapping[str, Cut],
    scale: TypeScale,
    group: str,
    *,
    starts: bool = False,
) -> _Unit:
    return _Unit(tuple(render(style, block, values, width, cuts, type_scale=scale)), group, starts)


#: The printer's colour bar: thin enough to read as a strip of inks, not as a line of type.
INK_BAR_PX = 10
#: The air a chart's own sentence keeps from its chart: close enough to read as its caption.
CHART_NOTE_AIR_PX = 5
#: The air between one chart's sentence and the next chart's own marks.
CHART_BLOCK_AIR_PX = 10
#: The air a column keeps above the folio: a record that pours to the last pixel prints into the
#: page's foot, and the critic's frame rule refuses it (measured on the 30 November render).
COLOPHON_FOOT_AIR_PX = 12

#: The block one chart's sentence prints in: the record's own note, so its type is the page's.
CHART_NOTE_BLOCK = "colophon-note"


def _above(
    style: Style, frame: Frame, record: ColophonFacts, cuts: Mapping[str, Cut], head: _Unit
) -> tuple[list[Primitive], int]:
    """The page's head, then the two charts, each with the one sentence that reads it.

    The order is the reader's (a magazine's back page, and the reference mock): the page says
    its own name, then shows the paper's inks and its shape, then the making-of. A general
    reader meets a chart and its meaning together: the sentence sits under the chart it
    explains, not in a band below it (D138's "each chart with a one-sentence headline", read at
    100 % on 1 December). The answer's second number is the page-y where the record's first
    line goes, measured as drawn, so a long sentence cannot print on the title.
    """
    above, y = written(
        head.parts,
        frame,
        owners=[(None, head.group, None)] * len(head.parts),
        top_px=frame.margin_top_px,
    )
    y += CHART_BLOCK_AIR_PX
    for chart in record.charts:
        marks = [one.model_copy(update={"y_px": y}) for one in _chart_marks(frame, record, chart)]
        if not marks:
            continue
        above.extend(marks)
        y += marks[0].h_px + CHART_NOTE_AIR_PX
        # The sentence is the chart's own caption, set at the chart's own measure: one line
        # under a full-width chart, so it reads as its headline and costs the record no air.
        parts = render(
            style,
            CHART_NOTE_BLOCK,
            {"colophon.note": chart.headline},
            frame.content_px,
            cuts,
            type_scale=frame.type_scale,
        )
        note, deep = written(
            parts,
            frame,
            owners=[(None, f"{SECTION}:{chart.kind}", None)] * len(parts),
            top_px=y,
        )
        above.extend(note)
        y = deep + CHART_BLOCK_AIR_PX
    return above, max(y - CHART_BLOCK_AIR_PX, frame.margin_top_px + head.height())


def _chart_marks(frame: Frame, record: ColophonFacts, chart: ColophonChart) -> list[Primitive]:
    """One chart's own marks: the ink strip, or the desk bars, placed at the page's head."""
    if chart.kind == "inks":
        return _ink_bar(frame, record.inks)
    bars = _desk_chart(frame, record.desks, ink=record.ink, paper=record.paper_ink)
    return [bars] if bars is not None else []


def _ink_bar(frame: Frame, inks: Sequence[ColophonInk]) -> list[Primitive]:
    """Every ink the edition used, in page order, as one full-bleed strip at the head.

    The reference is a press sheet's colour bar: the reader sees the paper's whole palette
    before reading a word of the record. The plan states each page's ink; the strip is drawn
    as one picture so a frame cannot disagree with itself about how many segments it holds.
    """
    if not inks:
        return []
    # The press sheet's strip runs the whole page; the page kit allows no ink outside the
    # content box (`critic/rules/space.py::frame`), so the bar takes the content width and
    # sits at the content's own top edge.
    width = frame.content_px
    share = 1000.0 / len(inks)
    rects = "".join(
        f'<rect x="{index * share:.2f}" y="0" width="{share + 0.02:.2f}" height="{INK_BAR_PX}" '
        f'fill="{one.ink or "none"}"/>'
        for index, one in enumerate(inks)
    )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{INK_BAR_PX}" '
        f'viewBox="0 0 1000 {INK_BAR_PX}" preserveAspectRatio="none">{rects}</svg>'
    )
    return [
        Primitive(
            type="picture",
            x_px=frame.margin_left_px,
            y_px=frame.margin_top_px,
            w_px=width,
            h_px=INK_BAR_PX,
            role="ground",
            src="data:image/svg+xml;charset=utf-8," + quote(svg, safe=""),
            alt="The inks this edition printed, in page order",
        )
    ]


def _desk_chart(
    frame: Frame, bars: Sequence[ColophonBar], ink: str, paper: str
) -> Primitive | None:
    """The paper's shape as one picture: a bar per desk, its name at the left.

    A general reader sees where the pages went without reading a table. Bars are drawn to the
    widest desk's share, so the chart's own scale is stated by the page's shape, and the names
    are set here because a chart of anonymous bars is not a chart.
    """
    if not bars:
        return None
    width = frame.content_px
    row = 34
    top = 28
    height = top + row * len(bars) + 8
    widest = max(one.pages for one in bars) or 1
    name_width = max(int(width * 0.24), max(len(one.name) for one in bars) * 8 + 6)
    name_width = min(name_width, int(width * 0.45))
    # Room for the number beside the longest bar: a figure clipped by the chart's own edge is a
    # defect, not a scale (first render, D138).
    room = width - name_width - 34
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">'
        f'<text x="0" y="12" font-family="Georgia, serif" font-size="11" '
        f'letter-spacing="1.2" fill="{ink}">PAGES BY DESK</text>'
    ]
    for index, one in enumerate(bars):
        y = top + index * row
        length = max(6, round(room * one.pages / widest))
        parts.append(
            # A ghost track behind every bar: a short bar still reads as a share of a whole.
            f'<text x="0" y="{y + 13}" font-family="Georgia, serif" font-size="14" '
            f'fill="{ink}">{_esc(one.name)}</text>'
            f'<rect x="{name_width}" y="{y}" width="{room}" height="16" fill="{ink}" '
            f'fill-opacity="0.08"/>'
            f'<rect x="{name_width}" y="{y}" width="{length}" height="16" fill="{ink}"/>'
            f'<text x="{name_width + length + 6}" y="{y + 13}" font-family="Georgia, serif" '
            f'font-size="12" fill="{ink}">{one.pages}</text>'
        )
    parts.append("</svg>")
    svg = "".join(parts)
    return Primitive(
        type="picture",
        x_px=frame.margin_left_px,
        y_px=frame.margin_top_px,
        w_px=width,
        h_px=height,
        role="ground",
        src="data:image/svg+xml;charset=utf-8," + quote(svg, safe=""),
        alt="Pages by desk: " + ", ".join(f"{one.name} {one.pages}" for one in bars),
    )


def _esc(text: str) -> str:
    """A chart's words, safe inside an SVG text node."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _page(
    style: Style,
    frame: Frame,
    head: _Unit,
    rest: Sequence[_Unit],
    *,
    first: int,
    above: Sequence[Primitive] = (),
    pour_top: int | None = None,
) -> tuple[Page, list[_Unit]]:
    """One page's columns, its measured record, and what the next page must carry."""
    del style  # the units are already measured; a page re-derives no width
    columns = len(frame.columns_px)
    width = frame.columns_px[0] if columns > 1 else frame.content_px
    gutter = frame.gutter_px if columns > 1 else 0
    top = frame.margin_top_px + head.height() if pour_top is None else pour_top
    room = frame.height_px - frame.margin_bottom_px - top - COLOPHON_FOOT_AIR_PX
    poured, left = _pour(list(rest), room, columns)
    overflow: list[_Unit] = []
    for index in range(len(poured) - 1, -1, -1):
        while len(poured[index]) > 1 and sum(one.height() for one in poured[index]) > room:
            overflow.insert(0, poured[index].pop())
    if overflow:
        left = [*overflow, *left]
    # The first page's head is placed above, with its charts (`_above`); a continuation page
    # prints its own head here, so a page never turns without saying what it continues.
    parts: list[Part] = [] if above else list(head.parts)
    owners: list[Owner] = [] if above else [(None, head.group, None)] * len(head.parts)
    for side, column in enumerate(poured):
        y = top - frame.margin_top_px
        for unit in column:
            parts.extend(
                replace(part, x_px=part.x_px + side * (width + gutter), y_px=part.y_px + y)
                for part in unit.parts
            )
            owners.extend([(None, unit.group, None)] * len(unit.parts))
            y += unit.height()
    primitives, deepest = written(parts, frame, owners=owners)
    primitives = [*above, *primitives]
    bottom = frame.height_px - frame.margin_bottom_px
    slack = max(bottom - deepest, 0)
    page = Page(
        n=first,
        role="colophon",
        section=SECTION,
        slack_px=slack,
        primitives=primitives,
        fit=[
            FitCode(
                step=5,
                code="fit.colophon_page",
                params={"units": len(poured), "field_px": slack},
            )
        ],
    )
    return page, left


def _pour(
    units: list[_Unit], per_column: int, columns: int
) -> tuple[list[list[_Unit]], list[_Unit]]:
    """Fill the columns to their measured foot, never ending one on a section head."""
    left = list(units)
    total = sum(unit.height() for unit in left)
    if columns > 1 and total <= per_column * columns:
        balanced: list[list[_Unit]] = []
        for column in range(columns):
            share = sum(unit.height() for unit in left) / (columns - column)
            taken: list[_Unit] = []
            height = 0
            while left and (height + left[0].height() <= share or not taken):
                if height and height + left[0].height() > share:
                    break
                height += left[0].height()
                taken.append(left.pop(0))
            # The balanced pour is where a head can end a column with one row under it: give
            # the head back so it opens the next column with its rows (D138, read at 100 %).
            column_units = _with_two_rows(_with_its_row(taken, left), left)
            column_units = _never_one_row_over(column_units, left)
            balanced.append(column_units)
        if not left:
            return balanced, []
        left = [unit for column in balanced for unit in column]
    out: list[list[_Unit]] = []
    for _ in range(columns):
        taken = []
        height = 0
        while left:
            needed = left[0].height() + (_first_row(left) if left[0].starts else 0)
            if taken and height + needed > per_column:
                break
            height += left[0].height()
            taken.append(left.pop(0))
        out.append(_never_one_row_over(_with_its_row(taken, left), left))
    return out, left


def _with_its_row(taken: list[_Unit], left: list[_Unit]) -> list[_Unit]:
    """A column that ends on a head borrows its first row, or gives the head back.

    A head with one row under it and the rest of its rows in the next column orphans that
    row: the reader turns the column and meets the rows with no head above them. So the head
    keeps two rows in its own column, or it opens the next column whole (`_with_two_rows`).
    """
    while taken and taken[-1].starts:
        if left and not left[0].starts:
            taken.append(left.pop(0))
            break
        if left:
            left.insert(0, taken.pop())
            continue
        taken.pop()
    return taken


def _never_one_row_over(taken: list[_Unit], left: list[_Unit]) -> list[_Unit]:
    """A list never turns the column on its last row: that row alone is an orphan.

    Every pour path ends a column through here (GAP-27), so the rule has one author.
    """
    if left and not left[0].starts and (len(left) == 1 or left[1].group != left[0].group):
        taken.append(left.pop(0))
    return taken


def _with_two_rows(taken: list[_Unit], left: list[_Unit]) -> list[_Unit]:
    """A head that ends a column with fewer than two rows takes them to the next column."""
    if not left:
        return taken
    heads = [index for index, unit in enumerate(taken) if unit.starts]
    if not heads:
        return taken
    head = heads[-1]
    if head == 0 or len(taken) - head - 1 >= 2:
        return taken
    left[:0] = taken[head:]
    del taken[head:]
    return taken


def _first_row(units: Sequence[_Unit]) -> int:
    for unit in units[1:3]:
        if not unit.starts:
            return unit.height()
    return 0
