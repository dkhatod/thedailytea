"""The rows a cover's layout block prints: the day's own material, wrapped to the measure.

A layout block's `rows` primitive sets one line a row (page kit §5: a row is drawn, not set),
so the composer hands it strings and the block measures each one. A row that runs past the
page's measure would be clipped by the reader, and §15 rule 9 says a headline is never cut:
so a long row wraps to a second line. A row's meta (`· 2 min`, `page 6`) is never split
(rule 11) — the words wrap first and the meta rides the last line. A row that cannot print in
two lines gives way, and the page states the limit (`fit.cover_row`).

The briefing prints the day's briefs. A cover drawn as a contents prints its desks' digests
when the paper has desks, else the rundown's own rows, else the feature list itself — at the
cover's own sizes, never as the small "also today" lines a picture cover uses.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.typeset import Cut, break_lines, width_px

from ..blocks import Part
from ..desks import reading_minutes
from .covers import CoverLayout

#: How many of the rundown's first rows a rundown edition's cover shows (§5).
COVER_RUNDOWN_ROWS = 5

#: How many briefs a briefing cover prints: the day's news, as many as the cover holds.
BRIEFING_ROWS = 6

#: How many of the day's own rows a cover drawn as a contents prints before the rest is named.
CONTENTS_ROWS = 6

#: The most lines one composed row may take at the measure before the band stops.
#: §15 rule 9: the title box takes the row's longest title (up to four lines for a brief), so
#: a narrow frame wraps a headline rather than cutting it; a row past this stops the band.
ROW_LINES = 3


@dataclass(frozen=True)
class Row:
    """One composed row: the words that may wrap, and the meta tail that never does."""

    text: str
    tail: str = ""

    def __str__(self) -> str:
        return f"{self.text}{self.tail}"


def layout_rows(
    layout: CoverLayout,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    pages: Mapping[str, int],
) -> list[Row]:
    """The rows a layout block prints: numbered briefs, the section digests, or the first rows."""
    if layout.name == "briefing":
        return _briefing_rows(plan, facts)
    if layout.name == "sections":
        return _contents_rows(plan, facts, pages)
    return [
        Row(facts[item_id].title)
        for item_id in first_rows(plan, COVER_RUNDOWN_ROWS)
        if item_id in facts
    ]


def rows_are_features(layout: CoverLayout, plan: EditorialPlan) -> bool:
    """Whether a contents cover's rows *are* the feature list: no desks and no rundown rows.

    Then the cover's small "also today" lines would print the same features a second time, so
    the caller lists none of them and the page's `refs` come from the rows instead.
    """
    return (
        layout.name == "sections"
        and not plan.desks
        and not any(group.item_ids for group in plan.rundown)
    )


def feature_row_items(plan: EditorialPlan) -> list[str]:
    """The features a contents cover prints as its rows, in the plan's order, lead excluded."""
    return [feature.item_id for feature in plan.features if feature.item_id != plan.lead][
        :CONTENTS_ROWS
    ]


def row_groups(
    rows: Sequence[Row], body: Sequence[Part], w_px: int, cuts: Mapping[str, Cut]
) -> tuple[list[list[str]], Reason | None]:
    """The composed rows as the line groups they print, each wrapped to the measure.

    The block's own `rows` part states every row's drawn width (`blocks._rows`), so this reads
    the truth rather than measuring the strings again: a line wider than `w_px` breaks where
    the words allow, at the cut and size the block set it in. A row that needs more than
    `ROW_LINES` lines stops the band there (the plan's rows are in weight order), and the
    finding says how many rows did not print.
    """
    part = next((one for one in body if one.type == "rows" and one.lines), None)
    cut = cuts.get(part.cut or "") if part is not None else None
    if part is None or cut is None:
        return [[str(row)] for row in rows], None
    groups: list[list[str]] = []
    dropped = 0
    for row, drawn in zip(rows, part.lines, strict=False):
        if drawn.width_px <= w_px:
            groups.append([drawn.text])
            continue
        lines = wrap_row(row, cut, part.size_px, w_px)
        if len(lines) <= ROW_LINES:
            groups.append(lines)
            continue
        # The day's rows are in the plan's weight order, so the band stops here: a later row
        # is never promoted over one that could not print whole (no early stop goes unnamed).
        dropped = len(rows) - len(groups)
        break
    finding = (
        Reason(
            kind="limit",
            code="fit.cover_row",
            params={"dropped": dropped, "rows": len(rows), "lines": ROW_LINES},
        )
        if dropped
        else None
    )
    return groups, finding


def wrap_row(row: Row, cut: Cut, size_px: int, w_px: int) -> list[str]:
    """A row wider than the measure as the lines it prints: words wrap, the meta never splits.

    The tail is measured first and held back from the room the words may use, so it always
    rides the last line whole (`· 2 min`, never `· 2` / `min`). A numbered row's wrapped
    lines stand under its title, not in the number column, so the break reserves that column
    for the first line alone: the continuation reads as the same row (the mockup's grid).
    """
    full = str(row)
    if width_px(full, cut, size_px) <= w_px:
        return [full]
    indent = _number_column(row.text)
    tail_w = width_px(row.tail, cut, size_px) if row.tail else 0
    indent_w = width_px(indent, cut, size_px) if indent else 0
    if w_px - tail_w <= 0:
        return [row.tail.strip() or full]
    first = [line.text for line in break_lines(row.text, cut, size_px, w_px - tail_w)]
    if len(first) > 1 and indent and indent_w and w_px - tail_w - indent_w > 0:
        # The first line takes the whole measure; the wrapped lines stand in the title column.
        rest = " ".join(first[1:])
        again = [line.text for line in break_lines(rest, cut, size_px, w_px - tail_w - indent_w)]
        lines = [first[0], *(f"{indent}{line}" for line in again)]
    else:
        lines = first
    lines[-1] = f"{lines[-1]}{row.tail}"
    return lines


#: A composed row's number column: two digits and the gap the composer sets after them.
NUMBER_COLUMN = re.compile(r"^\d{2}  ")


def _number_column(text: str) -> str:
    """The spaces a wrapped row's continuation lines stand under: the number column's width."""
    match = NUMBER_COLUMN.match(text)
    return " " * len(match.group(0)) if match else ""


def first_rows(plan: EditorialPlan, count: int) -> list[str]:
    """The rundown's first `count` items, in the plan's own order (the editor's by weight)."""
    out: list[str] = []
    for group in plan.rundown:
        for item_id in group.item_ids:
            if item_id not in out:
                out.append(item_id)
            if len(out) == count:
                return out
    return out


def _briefing_rows(plan: EditorialPlan, facts: Mapping[str, ItemFacts]) -> list[Row]:
    """The day's briefs, numbered, once each (`01  Title  ·  2 min`)."""
    rows: list[Row] = []
    for index, item_id in enumerate(_brief_items(plan)[:BRIEFING_ROWS], 1):
        item = facts.get(item_id)
        if item is not None:
            minutes = f"  ·  {item.length.value} min" if item.length else ""
            rows.append(Row(f"{index:02d}  {item.title}", minutes))
    return rows


def _contents_rows(
    plan: EditorialPlan, facts: Mapping[str, ItemFacts], pages: Mapping[str, int]
) -> list[Row]:
    """The contents cover's rows: the desks' digests, else the rundown, else the features."""
    desks: list[Row] = []
    for desk in plan.desks:
        page = pages.get(desk.item_ids[0]) if desk.item_ids else None
        minutes = reading_minutes(facts, desk.item_ids)
        said = f"{minutes} min" if minutes else ""
        desks.append(
            Row(
                f"{desk.name}  {len(desk.item_ids)} items",
                (f" · {said}" if said else "") + (f"  page {page}" if page else ""),
            )
        )
    if desks:
        return desks
    rundown: list[Row] = []
    for index, item_id in enumerate(first_rows(plan, CONTENTS_ROWS), 1):
        item = facts.get(item_id)
        if item is not None:
            rundown.append(Row(f"{index:02d}  {item.title}", _minutes(item)))
    if rundown:
        return rundown
    return [
        Row(
            f"{index:02d}  {facts[item_id].title}",
            _row_tail(facts[item_id], pages),
        )
        for index, item_id in enumerate(feature_row_items(plan), 1)
        if item_id in facts
    ]


def _row_tail(item: ItemFacts, pages: Mapping[str, int]) -> str:
    """A feature row's length and page: `  ·  24 min  page 6`, each only when it is stated."""
    minutes = f"  ·  {item.length.value} min" if item.length else ""
    page = pages.get(item.item_id)
    return minutes + (f"  page {page}" if page else "")


def _minutes(item: ItemFacts) -> str:
    """A row's length: `  ·  24 min`, or nothing when the facts state none."""
    return f"  ·  {item.length.value} min" if item.length else ""


def _brief_items(plan: EditorialPlan) -> list[str]:
    """The day's briefs, once each, in the plan's own order: rundown rows, then desk rows."""
    order = [
        *(item_id for group in plan.rundown for item_id in group.item_ids),
        *(item_id for desk in plan.desks for item_id in (*desk.briefs, *desk.rows)),
    ]
    seen: list[str] = []
    for item_id in order:
        if item_id not in seen:
            seen.append(item_id)
    return seen
