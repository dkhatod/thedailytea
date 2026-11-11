"""What each look reserves on the page, in the rows the page really draws.

One measurer per look, and one rule for all of them: measure entries in
**pixels**, sum those pixels across the block, and convert the running total to
page rows once. Rounding each entry on its own rounds every one of them up, and
the block then holds a gap the reader sees at its foot (lesson 31fb26a8, the
rule the brief already follows).

The look names, spans, defaults and resolution live in `looks.py`. This module
is only the geometry: given a look, its entries and the width they print at, how
many rows does each entry own.

Every constant here is the same face, size, leading and gap the component
draws (RULE-006). `docs/page-contract.md` §5 names the line maxima; the browser
calibration proves the two agree.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date, tzinfo
from typing import NamedTuple

from app.composition.facets import Art, Facets
from app.composition.measure import picture_rows
from app.composition.page_bounds import DAY_HEADER_ROWS, LINE_MAX_LINES, POINTER_MAX_LINES
from app.composition.page_measure import pointer_headline
from app.composition.sheet import PageGeometry
from app.composition.typography import TypeSpec, lines_of

# --- The pixel model -------------------------------------------------------

# A listings line at the ladder's 13 px step, one and a bit lines apart.
LINE_LEADING_PX = 18
# A row's title, its meta line and its clearance from the next entry.
ROW_TITLE_LEADING_PX = 18
ROW_META_LEADING_PX = 15
ENTRY_GAP_PX = 6
# A tile's caption, set at the ladder's 10 px step.
TILE_TITLE_LEADING_PX = 14
TILE_SUBTITLE_LEADING_PX = 13
TILE_CAPTION_GAP_PX = 4
# An agenda's day header and its time stub.
DAY_HEADER_PX = 16
AGENDA_STUB_LEADING_PX = 15
# The thumbnail's box in rows, and the span where it grows (design §5.4).
THUMB_ROWS_NARROW = 2
THUMB_ROWS_WIDE = 3
ROW_WIDE_SPAN = 8


def _type(spec: TypeSpec, size_px: int, width_px: int, *, weight: int = 400) -> TypeSpec:
    """One ladder step, on the measure it prints in."""
    return replace(spec, size_px=size_px, column_px=width_px, weight=weight)


def group_rows(heights: Sequence[int], leading_px: int) -> tuple[int, ...]:
    """Rows each entry owns, from the block's running pixel total.

    The running total, not each entry, decides where a row boundary falls, so
    the entries together fill exactly the rows the block reserves.
    """
    rows: list[int] = []
    before = 0
    for height in heights:
        after = before + height
        rows.append(max(1, -(-after // leading_px) - -(-before // leading_px)))
        before = after
    return tuple(rows)


def _joined(*values: str | None) -> str:
    return " · ".join(value for value in values if value)


def _text_rows(text: str, spec: TypeSpec, width_px: int, size_px: int, leading_px: int) -> int:
    return lines_of(text, _type(spec, size_px, width_px)) * leading_px


def line_entry_px(facets: Facets, width_px: int, spec: TypeSpec) -> int:
    """One listings line: `title · subtitle · badge`, wrapped to at most two."""
    text = _joined(facets.title, facets.subtitle, facets.badge)
    lines = min(LINE_MAX_LINES, max(1, lines_of(text, _type(spec, 13, width_px))))
    return lines * LINE_LEADING_PX + ENTRY_GAP_PX


def contents_entry_px(facets: Facets, width_px: int, spec: TypeSpec) -> int:
    """One contents line: a headline the pointer prints, and nothing else.

    The page letter is drawn at the end of the same line, inside the rows
    charged here (ADR-0045 §5), so a pointer cannot grow when its target page
    appears. `docs/page-contract.md` §3.5 bounds a pointer at two headline
    lines; `pointer_entries` is what makes the text two lines, so the charge and
    the print agree.
    """
    title = facets.title
    lines = min(POINTER_MAX_LINES, max(1, lines_of(title, _type(spec, 13, width_px))))
    return lines * LINE_LEADING_PX + ENTRY_GAP_PX


def pointer_entries(
    facets: Sequence[Facets], width_px: int, spec: TypeSpec
) -> tuple[Facets, ...]:
    """The pointers a reader is handed: each headline clipped to `POINTER_MAX_LINES`.

    A pointer headline is bounded at two lines (`docs/page-contract.md` §3), the rows it prints in
    are reserved before the solve (ADR-0053), and the drawer trusts that charge, so the text has to
    be two lines: a reserve the text can outrun is a page taller than its box, and neither the walk
    nor the drawer would see it. The clip is taken at the width the row is charged at, here, so the
    two cannot disagree.
    """
    return tuple(
        replace(entry, title=pointer_headline(entry.title or "", _type(spec, 13, width_px)).text)
        for entry in facets
    )


def row_entry_px(facets: Facets, width_px: int, span: int, spec: TypeSpec, leading_px: int) -> int:
    """One row: a square thumbnail beside a title, a meta line and (wide) a summary."""
    thumb_rows = THUMB_ROWS_WIDE if span >= ROW_WIDE_SPAN else THUMB_ROWS_NARROW
    text_px = _text_rows(facets.title, spec, width_px, 13, ROW_TITLE_LEADING_PX)
    meta = _joined(facets.subtitle, facets.place, facets.badge)
    if meta:
        text_px += _text_rows(meta, spec, width_px, 13, ROW_META_LEADING_PX)
    if span >= ROW_WIDE_SPAN and facets.summary:
        text_px += _text_rows(facets.summary, spec, width_px, 13, ROW_META_LEADING_PX)
    return max(thumb_rows * leading_px, text_px) + ENTRY_GAP_PX


def tile_caption_px(facets: Facets, width_px: int, spec: TypeSpec) -> int:
    """A tile's caption: a title of at most two lines, then a subtitle."""
    title_lines = min(2, max(1, lines_of(facets.title, _type(spec, 10, width_px, weight=700))))
    caption = title_lines * TILE_TITLE_LEADING_PX
    if facets.subtitle:
        caption += lines_of(facets.subtitle, _type(spec, 10, width_px)) * TILE_SUBTITLE_LEADING_PX
    return caption


def tile_aspects(arts: Sequence[Art | None], fallback: tuple[int, int]) -> tuple[int, int]:
    """The block's one tile aspect: the most common art aspect, ties to the first.

    A grid with two aspects has ragged rows, so a block picks one and every
    picture is cropped to its box. Items without art keep the same box, so the
    grid stays whole (design §5.5).
    """
    counts: dict[tuple[int, int], int] = {}
    order: list[tuple[int, int]] = []
    for art in arts:
        if art is None:
            continue
        if art.aspect not in counts:
            order.append(art.aspect)
        counts[art.aspect] = counts.get(art.aspect, 0) + 1
    if not order:
        return fallback
    return max(order, key=lambda aspect: counts[aspect])


def tile_entry_px(
    facets: Facets,
    width_px: int,
    aspect: tuple[int, int],
    spec: TypeSpec,
    leading_px: int,
) -> int:
    """A tile's picture box, its caption gap, and the caption itself."""
    picture_px = picture_rows(width_px, aspect, leading_px) * leading_px
    return picture_px + TILE_CAPTION_GAP_PX + tile_caption_px(facets, width_px, spec)


class GridBox(NamedTuple):
    """What one tile row of a set costs: its rows, the tile's box, the aspect."""

    rows: int
    tile_span: int
    width_px: int
    aspect: tuple[int, int]


def grid_geometry(
    facets: Sequence[Facets],
    span: int,
    geometry: PageGeometry,
    spec: TypeSpec,
    *,
    media: str | None,
) -> GridBox:
    """How one tile row prints for a set: its height, the tile's box, aspect.

    A grid draws one shared aspect and one shared caption height, so the worst
    item in the set sets the height of every tile (design §5.5). That is why a
    set, not a tile, is what has to change when a row cannot fit a page.
    """
    across = 3 if span >= 9 else 2
    tile_span = max(1, span // across)
    width_px = geometry.span_px(tile_span)
    fallback = (3, 2) if media == "video" else (1, 1)
    aspect = tile_aspects([one.art for one in facets], fallback)
    picture = picture_rows(width_px, aspect, spec.leading_px)
    caption_px = max((tile_caption_px(one, width_px, spec) for one in facets), default=0)
    caption = -(-(caption_px + TILE_CAPTION_GAP_PX) // spec.leading_px)
    return GridBox(picture + caption, tile_span, width_px, aspect)


def agenda_entry_px(facets: Facets, width_px: int, spec: TypeSpec) -> int:
    """An agenda entry: a time stub beside a title and a meta line."""
    text_px = _text_rows(facets.title, spec, width_px, 13, ROW_TITLE_LEADING_PX)
    meta = _joined(facets.place, facets.badge)
    if meta:
        text_px += _text_rows(meta, spec, width_px, 13, ROW_META_LEADING_PX)
    return max(AGENDA_STUB_LEADING_PX, text_px) + ENTRY_GAP_PX


def agenda_day(facets: Facets, timezone: tzinfo | None) -> str | None:
    """The owner's local day an entry belongs to, or None when it has no time.

    The composer groups by the timezone frozen with the edition, so the same
    edition always prints the same days.
    """
    if facets.when is None or timezone is None:
        return None
    return facets.when.astimezone(timezone).date().isoformat()


UNDATED_LABEL = "No date"


def agenda_day_labels(facets: Sequence[Facets], timezone: tzinfo | None) -> tuple[str | None, ...]:
    """The day header a group change forces, one entry per item.

    The header row is charged to the entry that opens a group, so the label
    travels with that entry, frozen: a past edition never re-groups, and the
    reader needs no timezone to draw what the composer charged (design §5.6).
    The test matches `entry_rows`, which opens a group on the first entry and
    when the day changes; an entry with no date only opens one after a dated
    group, so a wholly undated agenda prints no header.
    """
    labels: list[str | None] = []
    day: str | None = None
    for one in facets:
        current = agenda_day(one, timezone)
        if current != day:
            labels.append(UNDATED_LABEL if current is None else _day_label(current))
            day = current
        else:
            labels.append(None)
    return tuple(labels)


def _day_label(day: str) -> str:
    """`Sat 14 Nov`: a day header a reader can scan. Not locale-dependent, so a
    test can assert it and a paper prints the same on every machine."""
    parsed = date.fromisoformat(day)
    return f"{parsed:%a} {parsed.day} {parsed:%b}"


def entry_rows(
    look: str,
    facets: Sequence[Facets],
    span: int,
    geometry: PageGeometry,
    spec: TypeSpec,
    *,
    timezone: tzinfo | None = None,
) -> tuple[int, ...]:
    """Rows each entry of a look's block owns, at the width it prints.

    `story`, `brief` and `lead` are not measured here: `measure.rows_of` owns a
    story's body blocks. A look with no measurer raises, so a new name cannot
    silently reserve nothing.
    """
    width_px = geometry.span_px(span)
    leading = spec.leading_px
    if look == "line":
        return group_rows([line_entry_px(one, width_px, spec) for one in facets], leading)
    if look == "contents":
        return group_rows([contents_entry_px(one, width_px, spec) for one in facets], leading)
    if look == "row":
        # The thumbnail is a square of fixed rows at the left of the box, not a
        # fraction of the width: a full-width row would otherwise reserve a
        # page-sized picture and never fit (design §5.4). The text sets in what
        # the picture leaves.
        thumb_px = (THUMB_ROWS_WIDE if span >= ROW_WIDE_SPAN else THUMB_ROWS_NARROW) * leading
        text_px = max(1, width_px - thumb_px)
        heights = [row_entry_px(one, text_px, span, spec, leading) for one in facets]
        return group_rows(heights, leading)
    if look == "tile":
        aspect = tile_aspects([one.art for one in facets], (1, 1))
        return group_rows(
            [tile_entry_px(one, width_px, aspect, spec, leading) for one in facets], leading
        )
    if look == "agenda":
        # One height per entry, with the day header it opens folded in: the
        # header row is charged to the entry that opens the group, and
        # `_place_entries` moves one entry per row count (design §5.6). A
        # separate header height would shift every row onto its neighbour.
        heights: list[int] = []
        day: str | None = None
        header_px = 0
        for one in facets:
            current = agenda_day(one, timezone)
            if current != day:
                header_px = DAY_HEADER_ROWS * leading
                day = current
            heights.append(header_px + agenda_entry_px(one, width_px, spec))
            header_px = 0
        return group_rows(heights, leading)
    raise KeyError(f"no look measurer for {look!r}")


__all__ = [
    "AGENDA_STUB_LEADING_PX",
    "DAY_HEADER_PX",
    "ENTRY_GAP_PX",
    "LINE_LEADING_PX",
    "ROW_META_LEADING_PX",
    "ROW_TITLE_LEADING_PX",
    "ROW_WIDE_SPAN",
    "THUMB_ROWS_NARROW",
    "THUMB_ROWS_WIDE",
    "TILE_CAPTION_GAP_PX",
    "TILE_SUBTITLE_LEADING_PX",
    "TILE_TITLE_LEADING_PX",
    "agenda_day",
    "agenda_entry_px",
    "entry_rows",
    "grid_geometry",
    "group_rows",
    "line_entry_px",
    "pointer_entries",
    "row_entry_px",
    "tile_aspects",
    "tile_caption_px",
    "tile_entry_px",
]
