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
from ..colophon_facts import ColophonFacts, ColophonInk, colophon_facts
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
            page_count=estimate,
            more_page=more_page,
        )
        head, all_units = _units(style, record, frame, cuts, continued=False)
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
) -> tuple[_Unit, list[_Unit]]:
    """The head, then the record's measured blocks in the mockup's reading order."""
    width = frame.columns_px[0] if len(frame.columns_px) > 1 else frame.content_px
    scale = frame.type_scale
    title = style.labels["colophon.continued"] if continued else record.title
    day = "" if continued else record.day_label
    head = _unit(
        style,
        "colophon-head",
        {"colophon.title": title, "edition.label": day},
        width,
        cuts,
        scale,
        "colophon:head",
    )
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
        ("numbers", record.stats, ""),
        ("paper", record.paper, record.minutes_note),
        ("settings", record.settings, record.memory_note),
        ("why", (), ""),
        ("colours", record.accents, ""),
        ("sources", record.sources, record.quiet_note),
    ):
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
            role="rule",
            src="data:image/svg+xml;charset=utf-8," + quote(svg, safe=""),
            alt="The inks this edition printed, in page order",
        )
    ]


def _page(
    style: Style,
    frame: Frame,
    head: _Unit,
    rest: Sequence[_Unit],
    *,
    first: int,
    inks: Sequence[ColophonInk] = (),
) -> tuple[Page, list[_Unit]]:
    """One page's columns, its measured record, and what the next page must carry."""
    del style  # the units are already measured; a page re-derives no width
    columns = len(frame.columns_px)
    width = frame.columns_px[0] if columns > 1 else frame.content_px
    gutter = frame.gutter_px if columns > 1 else 0
    room = frame.height_px - frame.margin_top_px - frame.margin_bottom_px - head.height()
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
    primitives = [*_ink_bar(frame, inks), *primitives]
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
