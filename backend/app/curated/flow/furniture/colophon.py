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

from app.curated.contracts.common import FitCode, Reason
from app.curated.contracts.editorial import EditorialPlan, LedgerNumber
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, Primitive
from app.curated.contracts.style import Frame, Style, TypeScale
from app.curated.typeset import Cut

from ..block_layout import height_of
from ..blocks import Part
from ..colophon_facts import ColophonBar, ColophonFacts, ColophonInk, colophon_facts
from ..keyed import Keyed
from .page import render, written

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
    for estimate in (first, first + 1, first + 2):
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
        chart = _desk_chart(frame, record.desks, ink=record.ink, paper=record.paper_ink)
        drop = INK_BAR_PX + 14 + ((chart.h_px + 24) if chart is not None else INK_BAR_AIR_PX)
        head, all_units = _units(style, record, frame, cuts, continued=False, drop_px=drop)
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
                inks=record.inks if not written_pages else (),
                chart=chart if not written_pages else None,
            )
            written_pages.append(page)
            if not left:
                break
            offset += len(pending) - len(left)
            head, _ = _units(style, record, frame, cuts, continued=True)
        pages = written_pages
        if first + len(pages) - 1 == estimate:
            return pages, record.numbers()
    return pages, record.numbers() if record is not None else ()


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
    head_parts = render(
        style,
        "colophon-head",
        {"colophon.title": title, "edition.label": day},
        width,
        cuts,
        type_scale=scale,
    )
    if drop_px:
        head_parts = tuple(replace(part, y_px=part.y_px + drop_px) for part in head_parts)
    head = _Unit(tuple(head_parts), "colophon:head")
    units: list[_Unit] = []
    if not continued:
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
    for section, rows, note in (
        ("numbers", (), record.desks_headline),
        ("paper", record.paper, record.minutes_note),
        ("settings", record.settings, record.memory_note),
        ("why", (), ""),
        ("colours", record.accents, _joined(record.inks_headline, record.silent_note)),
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
                    f"colophon:{section}",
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
#: The air between the strip and the page's first line: a headline touching the bar reads as a
#: printing fault (first render, D138).
INK_BAR_AIR_PX = 26
#: The air a column keeps above the folio: a record that pours to the last pixel prints into the
#: page's foot, and the critic's frame rule refuses it (measured on the 30 November render).
COLOPHON_FOOT_AIR_PX = 26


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
    name_width = int(width * 0.24)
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
    inks: Sequence[ColophonInk] = (),
    chart: Primitive | None = None,
) -> tuple[Page, list[_Unit]]:
    """One page's columns, its measured record, and what the next page must carry."""
    del style  # the units are already measured; a page re-derives no width
    columns = len(frame.columns_px)
    width = frame.columns_px[0] if columns > 1 else frame.content_px
    gutter = frame.gutter_px if columns > 1 else 0
    room = (
        frame.height_px
        - frame.margin_top_px
        - frame.margin_bottom_px
        - head.height()
        - COLOPHON_FOOT_AIR_PX
    )
    poured, left = _pour(list(rest), room, columns)
    parts = list(head.parts)
    owners = [(None, head.group)] * len(head.parts)
    for side, column in enumerate(poured):
        y = head.height()
        for unit in column:
            parts.extend(
                replace(part, x_px=part.x_px + side * (width + gutter), y_px=part.y_px + y)
                for part in unit.parts
            )
            owners.extend([(None, unit.group)] * len(unit.parts))
            y += unit.height()
    primitives, deepest = written(parts, frame, owners=owners)
    above = [*_ink_bar(frame, inks)]
    if chart is not None:
        above.append(
            chart.model_copy(update={"y_px": frame.margin_top_px + INK_BAR_PX + INK_BAR_AIR_PX})
        )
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


def _joined(first: str, second: str) -> str:
    """Two notes of one band, in the order they are read."""
    return " ".join(one for one in (first, second) if one)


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
            balanced.append(_with_its_row(taken, left))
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
        out.append(_with_its_row(taken, left))
    return out, left


def _with_its_row(taken: list[_Unit], left: list[_Unit]) -> list[_Unit]:
    """A column that ends on a head borrows its first row, or gives the head back."""
    while taken and taken[-1].starts:
        if left and not left[0].starts:
            taken.append(left.pop(0))
            break
        if left:
            left.insert(0, taken.pop())
            continue
        taken.pop()
    return taken


def _first_row(units: Sequence[_Unit]) -> int:
    for unit in units[1:3]:
        if not unit.starts:
            return unit.height()
    return 0
