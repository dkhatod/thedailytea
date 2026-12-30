"""A row: several cells side by side, poured as one make-up unit (DK0404).

The owner's rule (plan §8.0): the grid holds. A row is how a newspaper's make-up desk builds
one — the cells share a title box (the longest title in the row, never cut), a brief box with
the same line count in every cell, and a meta line pinned to the foot of the cell. The row is
one column item: its height is its height, and the pour never splits it across a column or a
page, so two cells a reader sees side by side always stand level.

The blocks are the style's (`row-cell-title`, `row-cell-brief`, `row-cell-meta`); this module
measures them and places them, which is the one job a block cannot do, because a block prints
one item and a row prints several.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from functools import lru_cache

from app.curated.contracts.body_cut import PreviewGrid
from app.curated.contracts.editorial import format_minutes
from app.curated.contracts.facts import ItemFacts, source_display_name
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from .block_parts import BlockContext, Part, Slots
from .column_items import box_of, item_words
from .columns import Item
from .measure.block_layout import height_of, render

#: The least lines a brief takes: a one-line brief is a label, not a brief (owner, 16 Nov).
BRIEF_LINES = 2

#: The most lines a closing row's standfirst may take, which is how the foot is copyfitted.
#: A brief is a brief (rule 10 wants two full lines), and a page that prints twelve lines of
#: one closes its foot by spending the sitting (`length.over_sitting` is the judge of that).
MAX_BRIEF_LINES = 3

#: The space between a cell's title, its brief and its foot, and between two cells (§7.1).
CELL_GAP_PX = 6
GUTTER_PX = 16

#: How much a brief may share with its own headline before it is a repeat, not a line.
TITLE_ECHO = 0.8

#: A sentence ends here; a clause at the comma, the semicolon or the dash.
_SENTENCE_END = (". ", "! ", "? ")
_CLAUSE_END = ("; ", ", ", " — ")


def row(
    style: Style,
    cuts: Mapping[str, Cut],
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    widths: Sequence[int],
    *,
    gutter_px: int = GUTTER_PX,
    type_scale: TypeScale | None = None,
    picture: bool = False,
    group_id: str = "row",
    desk_id: str = "",
) -> Item:
    """One row: a cell a column, at one height, with every foot on the same baseline.

    `widths` gives the column widths the row spans (the frame's own). A row of one item takes
    the whole width and, when `picture` is set, prints its picture there: that is how a row
    closes on an odd last item without leaving a hole.
    """
    cells = [facts[one] for one in ids if one in facts]
    if not cells:
        raise ValueError("a row needs at least one cell")
    columns = (
        [sum(widths) + gutter_px * (len(widths) - 1)]
        if len(cells) == 1
        else list(widths)[: len(cells)]
    )
    titles = [
        _render(style, cuts, "row-cell-title", item_words(style, cell), cell, width, type_scale)
        for cell, width in zip(cells, columns, strict=True)
    ]
    briefs = [
        _brief(style, cuts, cell, width, type_scale, BRIEF_LINES)
        for cell, width in zip(cells, columns, strict=True)
    ]
    feet = [
        _render(
            style,
            cuts,
            "row-cell-meta",
            {"item.meta": meta_words(cell)},
            cell,
            width,
            type_scale,
        )
        for cell, width in zip(cells, columns, strict=True)
    ]
    # Every cell gets the same boxes: the longest title and the fullest brief make the row,
    # and every foot stands on the row's foot (the owner's make-up rule, 16 November).
    title_box = max(height_of(parts) for parts in titles)
    brief_box = max((height_of(parts) for parts in briefs), default=0)
    foot_box = max(height_of(parts) for parts in feet)
    out: list[Part] = []
    x = 0
    for index, (width, cell) in enumerate(zip(columns, cells, strict=True)):
        # Every part names its own cell: a reader opens the item under the words it clicked,
        # and the checker sees each cell print once (a row is several items in one unit).
        name = _cell_group(desk_id, cell.item_id)
        out.extend(_moved(titles[index], x, 0, cell.item_id, name))
        out.extend(_moved(briefs[index], x, title_box + CELL_GAP_PX, cell.item_id, name))
        out.extend(
            _moved(
                feet[index],
                x,
                title_box + CELL_GAP_PX + brief_box + CELL_GAP_PX,
                cell.item_id,
                name,
            )
        )
        x += width + gutter_px
    total = title_box + brief_box + foot_box + CELL_GAP_PX * 2
    if picture and cells[0].picture is not None and cells[0].picture.url:
        span = sum(columns) + gutter_px * (len(columns) - 1)
        art = _render(
            style, cuts, "row-cell-picture", item_words(style, cells[0]), cells[0], span, type_scale
        )
        out = [
            *out,
            *_moved(
                art,
                0,
                total + CELL_GAP_PX,
                cells[0].item_id,
                _cell_group(desk_id, cells[0].item_id),
            ),
        ]
        total += height_of(art) + CELL_GAP_PX
    return box_of(
        out,
        keep_with=1,
        item_id=cells[0].item_id,
        group_id=group_id,
        rows=tuple(cell.item_id for cell in cells),
    )


def preview_grid(
    style: Style,
    cuts: Mapping[str, Cut],
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    widths: Sequence[int],
    *,
    grid: PreviewGrid,
    principal: str = "preview",
    type_scale: TypeScale | None = None,
    one_credit: bool = False,
    fill_px: int | None = None,
) -> Item:
    """One uniform preview block: outlet, headline, first lines and minutes per cell.

    No cell carries a picture and every cell uses the same style blocks and the same box
    height. The grid is one make-up unit, so the pour cannot leave a hole in the middle.
    An incomplete last row shares the full measure among its cells instead of leaving a
    lower-right column hole (blind F-003), and a repeated source standfirst prints once per
    grid while its distinct headline stays (blind F-005). A grid given fill_px grows its
    rows to that room and pins each cell's meta to the row foot, so the page closes on ink
    instead of a trailing void. one_credit prints the story's one publisher: a source whose
    own name is a chain of newsletters names the first on a narrow cell, where the whole
    chain would run to three lines and read as a label, not a credit (the page-end band).
    """
    cells = [facts[identifier] for identifier in ids if identifier in facts]
    cells = cells[: grid.columns * grid.rows]
    if not cells:
        raise ValueError("a preview grid needs at least one cell")
    slot = sum(widths) + grid.gutter_px * (len(widths) - 1)
    columns = max(1, min(grid.columns, len(cells)))
    rows = -(-len(cells) // columns)
    group_id = f"preview:{principal}"
    cell_width = (slot - grid.gutter_px * (columns - 1)) // columns
    layout: list[tuple[int, int, int, int, int]] = []
    for index in range(len(cells)):
        row = index // columns
        position = index % columns
        count = min(columns, len(cells) - row * columns)
        if count < columns:
            width = (slot - grid.gutter_px * (count - 1)) // count if count > 1 else slot
            x = position * (width + grid.gutter_px)
        else:
            width = cell_width
            x = position * (cell_width + grid.gutter_px)
        layout.append((row, position, count, width, x))
    seen_briefs: set[str] = set()
    built: list[tuple[list[Part], list[Part], int, int, int]] = []
    for cell, (_row, _position, _count, width, _x) in zip(cells, layout, strict=True):
        credit = source_display_name(cell) or ""
        if one_credit:
            credit = credit.split("|", 1)[0].strip()
        brief_text = fit_brief(style, cuts, cell, width, type_scale, grid.brief_lines)
        if brief_text:
            key = " ".join(brief_text.casefold().split())
            if key in seen_briefs:
                brief_text = ""
            else:
                seen_briefs.add(key)
        blocks = (
            _render(
                style, cuts, grid.kicker_block, {"item.kicker": credit}, cell, width, type_scale
            ),
            _render(
                style,
                cuts,
                grid.title_block,
                {"item.title": cell.title or ""},
                cell,
                width,
                type_scale,
            ),
            _render(
                style,
                cuts,
                grid.brief_block,
                {"item.brief": brief_text},
                cell,
                width,
                type_scale,
            )
            if brief_text
            else [],
            _render(
                style, cuts, grid.meta_block, {"item.meta": length(cell)}, cell, width, type_scale
            ),
        )
        top_parts: list[Part] = []
        offset = 0
        for block in blocks[:-1]:
            if not block:
                continue
            if top_parts:
                offset += CELL_GAP_PX
            top_parts.extend(replace(part, y_px=part.y_px + offset) for part in block)
            offset += height_of(block)
        meta = list(blocks[-1])
        meta_offset = offset + (CELL_GAP_PX if top_parts and meta else 0)
        cell_height = max(offset, meta_offset + height_of(meta)) if meta else offset
        built.append((top_parts, meta, cell_height, width, 0))
    box_height = max(entry[2] for entry in built)
    if fill_px is not None and fill_px > 0:
        needed = -(-(fill_px - grid.gutter_px * (rows - 1)) // rows)
        box_height = max(box_height, needed)
    out: list[Part] = []
    for index, (cell, (top_parts, meta, _height, _width, _unused)) in enumerate(
        zip(cells, built, strict=True)
    ):
        row, position, count, _width, x = layout[index]
        row_y = row * (box_height + grid.gutter_px)
        out.extend(_moved(top_parts, x, row_y, cell.item_id, group_id))
        if meta:
            meta_h = height_of(meta)
            pinned = [
                replace(
                    part,
                    y_px=part.y_px + (box_height - meta_h),
                    align=(
                        "right"
                        if position == count - 1 and part.type == "text"
                        else part.align
                    ),
                )
                for part in meta
            ]
            out.extend(_moved(pinned, x, row_y, cell.item_id, group_id))
    return box_of(
        out,
        keep_with=1,
        item_id=principal,
        group_id=group_id,
        rows=tuple(cell.item_id for cell in cells),
    )


def meta_words(item: ItemFacts) -> str:
    """A cell's foot: its outlet and its length, in the paper's words.

    The author gives way first (the owner's rule): a cell has room for the source and the
    minutes, never for three names. The minutes are never cut.
    """
    parts = [one for one in (item.outlet, length(item)) if one]
    return " · ".join(parts)


def length(item: ItemFacts) -> str:
    """`4 min`, from the item's own facts: the only number a meta line may state."""
    if item.length is None:
        return ""
    value = format_minutes(item.length.value)
    return f"{value} min" if value else ""


def _brief(
    style: Style,
    cuts: Mapping[str, Cut],
    item: ItemFacts,
    width: int,
    type_scale: TypeScale | None,
    lines: int,
) -> list[Part]:
    """One cell's brief, cut to the row's shared line count, never below `BRIEF_LINES`."""
    return _render(
        style,
        cuts,
        "row-cell-brief",
        {"item.brief": fit_brief(style, cuts, item, width, type_scale, lines)},
        item,
        width,
        type_scale,
    )


def echoes_title(text: str, title: str) -> bool:
    """Whether a brief only restates its headline: a line the reader already has is no line.

    Answered once per pair of texts: the ratio compares two strings and nothing else, and the
    arrangement search asks the same cell the same question at every width (140 000 asks on one
    corpus day, and `difflib` is the most expensive call in a compose — 19 s of 68 s alone).
    """
    left = " ".join((text or "").casefold().split())
    right = " ".join((title or "").casefold().split())
    if not left or not right:
        return False
    return _echoes(left, right)


@lru_cache(maxsize=250_000)
def _echoes(left: str, right: str) -> bool:
    """The ratio itself, memoised by the two normalised texts."""
    from difflib import SequenceMatcher

    return SequenceMatcher(None, left, right).ratio() >= TITLE_ECHO


def _up_to(text: str, ends: Sequence[str]) -> str:
    """The text up to its last sentence or clause end, keeping the mark's own punctuation."""
    best = -1
    for mark in ends:
        at = text.rfind(mark, 0, len(text) - len(mark))
        if at > best:
            best = at
    if best < 0:
        return ""
    return text[:best].rstrip() + ("." if text[best] not in ".!?" else text[best])


def _render(
    style: Style,
    cuts: Mapping[str, Cut],
    block: str,
    values: Slots,
    item: ItemFacts,
    width: int,
    type_scale: TypeScale | None,
) -> list[Part]:
    return render(
        style,
        block,
        BlockContext(values=dict(values), item=item, type_scale=type_scale or TypeScale()),
        width,
        cuts,
    )


def _cell_group(desk_id: str, item_id: str) -> str:
    """A cell's group: its desk's, under the rundown's prefix, so a cell counts as a row."""
    return f"rundown:desk:{desk_id}:{item_id}"


def _moved(parts: Sequence[Part], x: int, y: int, item_id: str, group_id: str) -> list[Part]:
    """A cell's parts, placed at its column and its line, named by the item they print."""
    return [
        replace(part, x_px=part.x_px + x, y_px=part.y_px + y, item_id=item_id, group_id=group_id)
        for part in parts
    ]


from .brief import _lines as _lines  # noqa: E402 - re-export
from .brief import _sentences as _sentences  # noqa: E402 - re-export
from .brief import fit_brief as fit_brief  # noqa: E402 - re-export
