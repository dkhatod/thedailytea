"""The rows a cover's layout block prints: the day's own material, wrapped to the measure.

A layout block's `rows` primitive sets one line a row (page kit §5: a row is drawn, not set),
so the composer hands it strings and the block measures each one. A row that runs past the
page's measure would be clipped by the reader, and §15 rule 9 says a headline is never cut:
so a long row wraps to a second line. A row's meta (`· 2 min`, `page 6`) is never split
(rule 11) — the words wrap first and the meta rides the last line. A row that cannot print in
two lines gives way, and the page states the limit (`fit.cover_row`).

The briefing prints the day's briefs. A rundown edition's cover prints the first rows of its
rundown. A desk paper's sections cover now leads with ranked picks, so its desk counts are
one quiet furniture line in `cover.py`, not rows here.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import EditorialPlan, LedgerNumber, format_minutes
from app.curated.contracts.facts import ItemFacts
from app.curated.typeset import Cut, break_lines, width_px

from ..block_parts import Part
from .covers import CoverLayout

#: How many of the rundown's first rows a rundown edition's cover shows (§5).
COVER_RUNDOWN_ROWS = 5

#: How many briefs a briefing cover prints: the day's news, as many as the cover holds.
BRIEFING_ROWS = 6

#: The most lines one composed row may take at the measure before the band stops.
#: §15 rule 9: the title box takes the row's longest title (up to four lines for a brief), so
#: a narrow frame wraps a headline rather than cutting it; a row past this stops the band.
ROW_LINES = 3


@dataclass(frozen=True)
class Row:
    """One composed row: the words that may wrap, and the meta tail that never does."""

    text: str
    tail: str = ""
    numbers: tuple[LedgerNumber, ...] = ()
    """The ledger numbers this row prints, each with its key (ADR amendment 10 §1)."""

    def __str__(self) -> str:
        return f"{self.text}{self.tail}"


def layout_rows(
    layout: CoverLayout,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
) -> list[Row]:
    """The rows a layout block prints: the briefing's numbered briefs, or a rundown's first rows."""
    if layout.name == "briefing":
        return _briefing_rows(plan, facts)
    return [
        Row(facts[item_id].title)
        for item_id in first_rows(plan, COVER_RUNDOWN_ROWS)
        if item_id in facts
    ]


def row_groups(
    rows: Sequence[Row], body: Sequence[Part], w_px: int, cuts: Mapping[str, Cut]
) -> tuple[list[list[Row]], Reason | None]:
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
        return [[row] for row in rows], None
    groups: list[list[Row]] = []
    dropped = 0
    for row, drawn in zip(rows, part.lines, strict=False):
        if drawn.width_px <= w_px:
            groups.append([Row(drawn.text, numbers=row.numbers)])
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


def wrap_row(row: Row, cut: Cut, size_px: float, w_px: int) -> list[Row]:
    """A row wider than the measure as the lines it prints: words wrap, the meta never splits.

    The tail is measured first and held back from the room the words may use, so it always
    rides the last line whole (`· 2 min`, never `· 2` / `min`). A numbered row's wrapped
    lines stand under its title, not in the number column, so the break reserves that column
    for the first line alone: the continuation reads as the same row (the mockup's grid).
    """
    full = str(row)
    if width_px(full, cut, size_px) <= w_px:
        return [row]
    indent = _number_column(row.text)
    tail_w = width_px(row.tail, cut, size_px) if row.tail else 0
    indent_w = width_px(indent, cut, size_px) if indent else 0
    if w_px - tail_w <= 0:
        return [Row(row.tail.strip() or full, numbers=row.numbers)]
    first = [line.text for line in break_lines(row.text, cut, size_px, w_px - tail_w)]
    if len(first) > 1 and indent and indent_w and w_px - tail_w - indent_w > 0:
        # The first line takes the whole measure; the wrapped lines stand in the title column.
        rest = " ".join(first[1:])
        again = [line.text for line in break_lines(rest, cut, size_px, w_px - tail_w - indent_w)]
        lines = [first[0], *(f"{indent}{line}" for line in again)]
    else:
        lines = first
    lines[-1] = f"{lines[-1]}{row.tail}"
    return [Row(line, numbers=row.numbers) for line in lines]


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
            value = format_minutes(item.length.value) if item.length else ""
            minutes = f"  ·  {value} min" if value else ""
            key = f"item.{item_id}.source"
            number = plan.ledger.numbers.get(key) if plan.ledger is not None else None
            rows.append(Row(f"{index:02d}  {item.title}", minutes, (number,) if number else ()))
    return rows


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
