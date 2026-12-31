"""The preview grid: one uniform preview block, balanced and deduplicated.

An incomplete last row shares the full measure among its cells instead of leaving a lower-right
column hole (blind F-003), a repeated source standfirst prints once per grid while its distinct
headline stays (blind F-005), and a grid given fill_px grows its rows to the room it is offered
with each meta pinned to the row foot.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.body_cut import PreviewGrid
from app.curated.contracts.facts import ItemFacts, source_display_name
from app.curated.contracts.style import Style, TypeScale
from app.curated.typeset import Cut

from .block_parts import Part
from .column_items import Item, box_of
from .makeup_row import CELL_GAP_PX, _moved, _render, fit_brief, length
from .measure.block_layout import height_of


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
                        "right" if position == count - 1 and part.type == "text" else part.align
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


def filled_grid(
    style: Style,
    cuts: Mapping[str, Cut],
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    widths: Sequence[int],
    *,
    grid: PreviewGrid,
    principal: str,
    type_scale: TypeScale | None,
    fill_px: int,
    limit_px: int,
) -> Item | None:
    """A preview grid grown to the page room when it fits, else None."""
    if fill_px <= 0 or limit_px <= 0:
        return None
    filled = preview_grid(
        style,
        cuts,
        facts,
        ids,
        widths,
        grid=grid,
        principal=principal,
        type_scale=type_scale,
        fill_px=fill_px,
    )
    over = filled.height_px - limit_px
    if over > 0:
        filled = preview_grid(
            style,
            cuts,
            facts,
            ids,
            widths,
            grid=grid,
            principal=principal,
            type_scale=type_scale,
            fill_px=fill_px - over,
        )
    return filled if filled.height_px <= limit_px else None


def exhibit_preview_grid(
    style: Style,
    cuts: Mapping[str, Cut],
    facts: Mapping[str, ItemFacts],
    pool: Sequence[str],
    width: int,
    frame_id: str,
    *,
    principal: str,
    type_scale: TypeScale | None,
    base_px: int,
    limit_px: int,
    body_room: int,
) -> tuple[list[str], Item | None]:
    """The exhibit's preview grid: ask the room for rows, then grow the grid to fill it."""
    preview = style.body_cut.preview
    if frame_id != "a4" or frame_id not in preview.frames:
        return [], None
    top = base_px + style.tokens.spacing_px[3]
    room = limit_px - top
    best: tuple[list[str], Item, int] | None = None
    for rows in range(preview.rows, preview.rows + 2):
        ids = list(pool[: preview.columns * rows])
        if not ids:
            break
        candidate = preview_grid(
            style,
            cuts,
            facts,
            ids,
            [width],
            grid=preview.model_copy(update={"rows": rows}),
            principal=principal,
            type_scale=type_scale,
        )
        if candidate.height_px <= room:
            best = (ids, candidate, rows)
            continue
        break
    if best is None:
        return [], None
    ids, grid, chosen_rows = best
    if top + grid.height_px > limit_px:
        return [], None
    filled = filled_grid(
        style,
        cuts,
        facts,
        ids,
        [width],
        grid=preview.model_copy(update={"rows": chosen_rows}),
        principal=principal,
        type_scale=type_scale,
        fill_px=body_room - top,
        limit_px=limit_px - top,
    )
    return ids, filled if filled is not None else grid
