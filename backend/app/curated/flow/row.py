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
from app.curated.contracts.frame import A4_SCALE
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from .block_layout import height_of, render
from .blocks import BlockContext, Part, Slots
from .columns import Item
from . import memo as memo_mod
from .pieces import box_of, item_words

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
) -> Item:
    """One uniform preview block: outlet, headline, first lines and minutes per cell.

    No cell carries a picture and every cell uses the same style blocks and the same box
    height. The grid is one make-up unit, so the pour cannot leave a hole in the middle.
    `one_credit` prints the story's one publisher: a source whose own name is a chain of
    newsletters names the first on a narrow cell, where the whole chain would run to three
    lines and read as a label, not a credit (the page-end band).
    """
    cells = [facts[identifier] for identifier in ids if identifier in facts]
    cells = cells[: grid.columns * grid.rows]
    if not cells:
        raise ValueError("a preview grid needs at least one cell")
    slot = sum(widths) + grid.gutter_px * (len(widths) - 1)
    cell_width = (slot - grid.gutter_px * (grid.columns - 1)) // grid.columns
    group_id = f"preview:{principal}"
    out: list[Part] = []
    boxes: list[list[Part]] = []
    for cell in cells:
        credit = source_display_name(cell) or ""
        if one_credit:
            credit = credit.split("|", 1)[0].strip()
        blocks = (
            _render(
                style,
                cuts,
                grid.kicker_block,
                {"item.kicker": credit},
                cell,
                cell_width,
                type_scale,
            ),
            _render(
                style,
                cuts,
                grid.title_block,
                {"item.title": cell.title or ""},
                cell,
                cell_width,
                type_scale,
            ),
            _render(
                style,
                cuts,
                grid.brief_block,
                {
                    "item.brief": fit_brief(
                        style, cuts, cell, cell_width, type_scale, grid.brief_lines
                    )
                },
                cell,
                cell_width,
                type_scale,
            ),
            _render(
                style,
                cuts,
                grid.meta_block,
                {"item.meta": length(cell)},
                cell,
                cell_width,
                type_scale,
            ),
        )
        stacked: list[Part] = []
        offset = 0
        for block in blocks:
            stacked.extend(replace(part, y_px=part.y_px + offset) for part in block)
            offset += height_of(block) + CELL_GAP_PX
        boxes.append(stacked)
    box_height = max(height_of(parts) for parts in boxes)
    for index, (cell, parts) in enumerate(zip(cells, boxes, strict=True)):
        column = index % grid.columns
        row = index // grid.columns
        out.extend(
            _moved(
                parts,
                column * (cell_width + grid.gutter_px),
                row * (box_height + grid.gutter_px),
                cell.item_id,
                group_id,
            )
        )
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


def fit_brief(
    style: Style,
    cuts: Mapping[str, Cut],
    item: ItemFacts,
    width: int,
    type_scale: TypeScale | None,
    lines: int,
) -> str:
    """The brief, cut at a sentence and never in the middle of one (§15 rule 10).

    The brief takes as many of the item's own sentences as fit the box, in order, and stops on
    a full stop; a text with no sentence mark that fits prints no brief at all, and the cell
    keeps its title and its foot. A brief never ends in an ellipsis.

    The answer is a pure function of the frozen objects passed (the item, the style, the
    cuts, the frame scale and the box), so the request's memo keeps it: the page end asks
    the same cell the same question across every candidate of one walk.
    """
    memo = memo_mod.active()
    if memo is not None:
        key = (id(style), id(cuts), id(item), width, id(type_scale), lines)
        hit = memo.briefs.get(key)
        if (
            hit is not None
            and hit[0] is style
            and hit[1] is cuts
            and hit[2] is item
            and hit[3] is type_scale
        ):
            memo.hits["brief"] += 1
            return hit[4]
    value = _fit_brief(style, cuts, item, width, type_scale, lines)
    if memo is not None:
        memo.misses["brief"] += 1
        memo.briefs[key] = (style, cuts, item, type_scale, value)
        memo._bounded(memo.briefs)
    return value


def _fit_brief(
    style: Style,
    cuts: Mapping[str, Cut],
    item: ItemFacts,
    width: int,
    type_scale: TypeScale | None,
    lines: int,
) -> str:
    text = str(item_words(style, item)["item.brief"])
    if echoes_title(text, item.title):
        return ""
    if _lines(style, cuts, text, item, width, type_scale) <= lines:
        return text
    kept = ""
    for sentence in _sentences(text):
        candidate = f"{kept}{sentence}".strip()
        if _lines(style, cuts, candidate, item, width, type_scale) > lines:
            break
        kept = candidate
    return kept


def _sentences(text: str) -> list[str]:
    """The text's sentences, each with its own mark and its trailing space."""
    out: list[str] = []
    start = 0
    for index, char in enumerate(text):
        if char in ".!?" and (index + 1 == len(text) or text[index + 1] == " "):
            out.append(text[start : index + 1] + (" " if index + 1 < len(text) else ""))
            start = index + 1
    if start < len(text):
        out.append(text[start:])
    return out


def _lines(
    style: Style,
    cuts: Mapping[str, Cut],
    text: str,
    item: ItemFacts,
    width: int,
    type_scale: TypeScale | None,
) -> int:
    parts = _render(style, cuts, "row-cell-brief", {"item.brief": text}, item, width, type_scale)
    return max((len(part.lines) for part in parts), default=0)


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
        BlockContext(values=dict(values), item=item, type_scale=type_scale or A4_SCALE),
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
