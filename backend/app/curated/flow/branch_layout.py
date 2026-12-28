"""The branches of a block: where a run's children stand, and the room they take.

`block_layout` measures a block; this module places it. A stack puts its children under one
another, a row beside each other, a flow wraps them, a layer stands a picture under a stack,
and a repeat draws one cell per item. Each branch returns its parts and the height it
advances, so a page never re-derives what a block already measured (page kit §5, §8).

Split out of `block_layout` at the 700-line ceiling (CV1b/3): a move, not a rewrite, so the
composed pages are byte-identical.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import Picture
from app.curated.contracts.form_route import passes_predicate
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Primitive as StylePrimitive
from app.curated.contracts.style import Style
from app.curated.typeset import Cut

from . import koma
from .block_parts import BlockContext, Part, copy_part, leaf
from .column_widths import natural_part, widths_of


def _requires(node: StylePrimitive, ctx: BlockContext, findings: list[Reason]) -> bool:
    """Whether the node's own `requires` rules pass, in the route's one predicate language.

    The rule is data on the node: a billing cell states the fact it bills, so a billing band
    never prints a label over nothing (the manager's ruling, 1 Dec). The reason names the
    cell and the fact, so the page says what it left out and why.
    """
    for predicate in node.requires:
        if not passes_predicate(predicate, _stated(ctx.values.get(predicate.path))):
            findings.append(
                Reason(
                    kind="facts",
                    code=node.states or "fact.cell.absent",
                    params={
                        "cell": str(node.id or node.style or node.type),
                        "path": predicate.path,
                    },
                )
            )
            return False
    return True


def _stated(value: object) -> object:
    """A slot's value, with an empty string read as the absent fact it is.

    A slot that fills a cell is a string, and `values_for` states `""` for a fact the item
    does not hold (`entry.studio` on a source that names no maker). `present` asks whether
    the fact is stated, and an empty word is not a statement: without this a billing cell
    printed its label over nothing (`STUDIO` with no studio under it).
    """
    if isinstance(value, str) and not value.strip():
        return None
    return value


def x_of(part: Part, x_px: int, w_px: int) -> int:
    """Where a leaf part stands across its box: a vertical run honours its own edge.

    A horizontal text part is drawn in a box as wide as its measure, so the reader aligns
    its lines inside that box and the part's own width is the drawn ink. A vertical run is
    the opposite: one glyph per line, so its box is as wide as its widest glyph and the
    reader has nothing to align in. `align: right` is therefore the layout's to honour, and
    it is what stands a book's spine on the sheet's trailing edge.
    """
    if part.vertical and part.align == "right":
        return x_px + max(0, w_px - part.w_px)
    return x_px


def _place(
    style: Style,
    primitives: Sequence[StylePrimitive],
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    x_px: int,
    y_px: int,
    findings: list[Reason],
) -> tuple[list[Part], int]:
    """Lay a run of primitives out at (x, y): its parts, and the height it advances.

    A stack puts each child under the one before it; a row puts them side by side on one
    line; a flow puts them side by side and starts a new line when the next one will not
    fit (page kit §5's pairing line). Each part's `y_px` is where it is drawn, so a page
    never has to re-derive the layout `height_of` already used.
    """
    out: list[Part] = []
    advance = 0
    for primitive in primitives:
        if primitive.requires and not _requires(primitive, ctx, findings):
            # A node whose fact is absent prints nothing and takes no room (the manager's
            # ruling, 1 Dec): a billing cell states its own fact, so no label prints over
            # nothing. The reason names the cell and the fact it wanted.
            continue
        child_ctx = ctx
        if primitive.entry is not None and ctx.entry_scope is not None:
            # A row that states `entry: 1` prints the second show, and everything under
            # it: one field instead of a `slot` mode, so a three-show page is three rows.
            # The scope is the child's, never the loop's: a sibling after the second show
            # prints the first again (two halves that share one stack, CV1b).
            values, picture = ctx.entry_scope(primitive.entry)
            child_ctx = replace(
                ctx,
                values=values,
                picture=picture or ctx.picture,
                entry_index=primitive.entry,
            )
        glue = _glue(primitive, ctx.frame_id)
        overlay = primitive.type == "layer" and not any(
            one.type == "picture" for one in primitive.children
        )
        # An overlay stands at its box's top, after the siblings it stands over: a page
        # shape's masthead is drawn last on the plate it names, never a row of its own.
        top = (y_px if overlay else y_px + advance) + glue
        if primitive.type in ("stack", "row", "flow", "layer") and primitive.pad_px:
            # A padded branch insets its children's box and keeps its own: a page's margin
            # inside its row, an overlay's stack inset from the plate it stands on.
            parts, height = _padded(style, primitive, child_ctx, w_px, cuts, x_px, top, findings)
        elif primitive.type == "stack":
            room = child_ctx.box_h_px or 0
            parts, height = _stack(
                style, primitive, child_ctx, w_px, cuts, x_px, top, findings, room
            )
        elif primitive.type == "row":
            parts, height = _row(style, primitive, child_ctx, w_px, cuts, x_px, top, findings)
        elif primitive.type == "flow":
            parts, height = _flow(style, primitive, child_ctx, w_px, cuts, x_px, top, findings)
        elif primitive.type == "repeat":
            parts, height = _repeat(style, primitive, child_ctx, w_px, cuts, top, x_px, findings)
        elif primitive.type == "board":
            parts, height = _board(style, primitive, child_ctx, w_px, cuts, top, x_px, findings)
        elif primitive.type == "layer":
            parts, height = _layer(style, primitive, child_ctx, w_px, cuts, x_px, top, findings)
        else:
            part = leaf(style, primitive, child_ctx, w_px, cuts, glue, findings)
            if part is None:
                # A part that printed nothing still states where the next one starts: the
                # glue is the space between its neighbours, not the part's own height. Keeping
                # it is what holds the style's 12 px under a column picture when the source
                # states no series (the owner's r9 pp14-15: picture bottom met the title at 0).
                if not (child_ctx.omit_empty_deck_gap and primitive.text == "{item.deck}"):
                    advance += glue
                continue
            parts = [
                copy_part(
                    part,
                    x_px=x_of(part, x_px, w_px),
                    y_px=top,
                    source=primitive,
                    entry=child_ctx.entry_index,
                )
            ]
            height = part.height_px
        out.extend(parts)
        if not overlay:
            # An overlay stands over the siblings it follows (`top` above) and takes no room:
            # charging its height pushed every later child past the box it was solved in.
            advance += glue + height
    return out, advance


def _cell_rows(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    take: int,
    start: int,
    cells: int,
    w_px: int,
    gap: int,
    row_gap: int,
    weights: Sequence[float],
    cuts: Mapping[str, Cut],
    findings: list[Reason],
) -> list[int]:
    """Each row's own height: its tallest cell, plate and words measured together.

    A wall whose rows share the box equally instead prints a phone's second row over its
    first: a 268 px cover, a 96 px number and a name need 430 of the 346 it would get.
    """
    widths = koma.column_widths(w_px, list(weights)[:cells], gap)
    rows = max(1, -(-take // cells))
    out: list[int] = []
    for row in range(rows):
        tallest = 0
        for column in range(cells):
            index = start + row * cells + column
            if index >= start + take:
                break
            if ctx.entry_scope is not None:
                values, picture = ctx.entry_scope(index)
            else:
                values, picture = ctx.values, ctx.picture
            inner = replace(
                ctx,
                values=values,
                picture=picture or ctx.picture,
                entry_index=index,
                box_h_px=0,
                focal=None,
            )
            _parts, height = _place(
                style, primitive.children, inner, widths[column], cuts, 0, 0, findings
            )
            tallest = max(tallest, height)
        out.append(max(1, tallest))
    return out


def _repeat(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    y_px: int,
    x_px: int,
    findings: list[Reason],
) -> tuple[list[Part], int]:
    """One child block per item, in `cells` columns and at most `max_rows` rows.

    A repeat never paginates: the rows it cannot stand on this box are stated as a reason
    and the recipe pages the rest (`fit.repeat_overflow`). Each instance gets its own entry,
    so the words and the picture come from the item, never from a mode flag.
    """
    cells = max(1, primitive.cells or 1)
    gap = primitive.gap_px or 0
    row_gap = primitive.row_gap_px or 0
    start = primitive.entry or 0
    count = max(0, (ctx.entry_count or len(ctx.rows)) - start)
    take = count if primitive.max_rows is None else min(count, cells * primitive.max_rows)
    base = primitive.weights or (1.0,) * cells
    # A stated cell height is a row height: `fill` shares the box's room between the rows,
    # `share` takes that fraction. None measures each cell's own content.
    cell_h = 0
    cell_rule = primitive.cell_height
    if cell_rule is not None and ctx.box_h_px:
        rows = max(1, -(-take // cells))
        if cell_rule.fill:
            cell_h = max(1, (ctx.box_h_px - row_gap * (rows - 1)) // rows)
        elif cell_rule.share is not None:
            cell_h = max(1, round(ctx.box_h_px * cell_rule.share))
    out: list[Part] = []
    if primitive.weights is not None:
        # A weighted repeat (a koma): gather each item's words and picture once, so the
        # generic partition knows every weight and the aspect each cell prefers.
        facts: list[float] = []
        aspects: list[float | None] = []
        for offset in range(take):
            index = start + offset
            if ctx.entry_scope is not None:
                values, picture = ctx.entry_scope(index)
            else:
                values, picture = ctx.values, ctx.picture
            facts.append(_fact_weight(values))
            aspects.append(_aspect_of(picture))
        measured_rows: list[int] | None = None
        if cell_rule is None:
            # A panel's own height: its plate plus its words. A wall that shares the box
            # between its rows instead prints a phone's second row over its first (a
            # 268 px cover, a 96 px number and a name need 430 of the 346 it would get).
            measured_rows = _cell_rows(
                style,
                primitive,
                ctx,
                take,
                start,
                cells,
                w_px,
                gap,
                row_gap,
                koma.weights_for(base, facts),
                cuts,
                findings,
            )
        part = koma.partition(
            (x_px, y_px, w_px, ctx.box_h_px or 0),
            koma.weights_for(base, facts),
            columns=cells,
            gutter_px=gap,
            row_gap_px=row_gap,
            min_cell_px=primitive.min_cell_px or 0,
            aspects=aspects,
            fill_height=cell_h or None,
            row_heights=measured_rows,
            template=base,
        )
        if part.reason is not None:
            findings.append(part.reason)
        for cell in part.cells:
            index = start + cell.index
            cell_box = (cell.x_px, cell.y_px, cell.w_px, cell.h_px)
            if ctx.cell_scope is not None:
                values, picture, focal = ctx.cell_scope(index, cell_box)
            elif ctx.entry_scope is not None:
                values, picture = ctx.entry_scope(index)
                focal = None
            else:
                values, picture, focal = ctx.values, ctx.picture, None
            inner = replace(
                ctx,
                values=values,
                picture=picture or ctx.picture,
                entry_index=index,
                box_h_px=cell.h_px,
                focal=focal,
            )
            parts, _height = _place(
                style, primitive.children, inner, cell.w_px, cuts, cell.x_px, cell.y_px, findings
            )
            out.extend(parts)
        bottom = part.cells[-1].y_px + part.cells[-1].h_px if part.cells else y_px
        if count > take:
            findings.append(
                Reason(
                    kind="limit",
                    code="fit.repeat_overflow",
                    params={"rows": count, "cells": cells, "unplaced": count - take},
                )
            )
        return out, max(0, bottom - y_px)
    # The uniform repeat: every column the same width, each row as tall as its content.
    cell_w = max(1, (w_px - gap * (cells - 1)) // cells)
    cursor = y_px
    placed = 0
    while placed < take:
        tallest = 0
        for column in range(cells):
            if placed >= take:
                break
            index = start + placed
            cell_h_now = cell_h or ctx.box_h_px
            cell_x = x_px + column * (cell_w + gap)
            if ctx.cell_scope is not None:
                values, picture, focal = ctx.cell_scope(index, (cell_x, cursor, cell_w, cell_h_now))
            elif ctx.entry_scope is not None:
                values, picture = ctx.entry_scope(index)
                focal = None
            else:
                values, picture, focal = ctx.values, ctx.picture, None
            inner = replace(
                ctx,
                values=values,
                picture=picture or ctx.picture,
                entry_index=index,
                box_h_px=cell_h_now,
                focal=focal,
            )
            parts, height = _place(
                style, primitive.children, inner, cell_w, cuts, cell_x, cursor, findings
            )
            out.extend(parts)
            tallest = max(tallest, cell_h or height)
            placed += 1
        cursor += tallest + row_gap
    if count > take:
        findings.append(
            Reason(
                kind="limit",
                code="fit.repeat_overflow",
                params={"rows": count, "cells": cells, "unplaced": count - take},
            )
        )
    return out, max(0, cursor - row_gap - y_px) if out else 0


def _board(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    y_px: int,
    x_px: int,
    findings: list[Reason],
) -> tuple[list[Part], int]:
    """One board: the negotiation's boxes drawn, and the reasons it states.

    A board is a `repeat` whose boxes are *negotiated*: the same children, the same items, and the
    packer deciding each cell's width and the band's height so the run fills the measure exactly.
    The box's height is the region's, because a board that does not know the room it stands in
    cannot price the air it leaves — and the air is the whole point of the search.
    """
    from app.curated.contracts.board import BoardBox

    from .settle.board_cells import shelf_parts

    room = ctx.box_h_px or 0
    if room <= 0 or w_px <= 0:
        findings.append(
            Reason(
                kind="layout",
                code="board.no_box",
                params={"w_px": int(w_px), "h_px": int(room)},
            )
        )
        return [], 0
    parts, height, _plan = shelf_parts(
        style,
        primitive,
        ctx,
        BoardBox(w=w_px, h=room),
        cuts,
        x_px,
        y_px,
        findings,
        rules=style.board_row(primitive.preset, look=ctx.board_preset),
    )
    return parts, height


def _fact_weight(values: Mapping[str, object]) -> float:
    """A cell's own weight from its words: a double cell is `entry.weight` 2."""
    raw = values.get("entry.weight", 1)
    if isinstance(raw, (int, float)):
        return max(1.0, float(raw))
    if isinstance(raw, str):
        try:
            return max(1.0, float(raw))
        except ValueError:
            return 1.0
    return 1.0


def _aspect_of(picture: Picture | None) -> float | None:
    """A cell's preferred aspect (height / width) from its art's measured pixels."""
    if picture is None:
        return None
    capacity = of(picture).capacity
    if capacity.px_w and capacity.px_h:
        return capacity.px_h / capacity.px_w
    return None


def _stack(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    x_px: int,
    y_px: int,
    findings: list[Reason],
    room: int,
) -> tuple[list[Part], int]:
    """A stack's children under one another; `align_items` places the run in its box.

    The run itself never changes - only where it stands: `start` at the box's top (every
    block before a page shape), `end` from its foot, `center` with the spare divided above
    and below it. A page's group of rows (a diptych's plates, numerals and billing) states
    `center`, so the air stands outside the group and the poster never parts from its own
    numeral. Only the stack a region solved its box for may centre: a nested stack keeps
    `start`, because the box it sees is its region's, not its own.
    """
    parts, height = _place(style, primitive.children, ctx, w_px, cuts, x_px, y_px, findings)
    if primitive.align_items == "start" or room <= height:
        return parts, height
    spare = room - height
    offset = spare // 2 if primitive.align_items == "center" else spare
    if not offset:
        return parts, height
    return [copy_part(part, y_px=part.y_px + offset) for part in parts], height


def _padded(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    x_px: int,
    y_px: int,
    findings: list[Reason],
) -> tuple[list[Part], int]:
    """A branch's children, measured in the branch's own box inset by its padding."""
    top, right, bottom, left = primitive.pads_for(ctx.frame_id)
    inner_w = max(0, w_px - left - right)
    inner_x, inner_y = x_px + left, y_px + top
    if primitive.type == "row":
        parts, height = _row(style, primitive, ctx, inner_w, cuts, inner_x, inner_y, findings)
    elif primitive.type == "flow":
        parts, height = _flow(style, primitive, ctx, inner_w, cuts, inner_x, inner_y, findings)
    elif primitive.type == "layer":
        parts, height = _layer(
            style, primitive, ctx, w_px, cuts, x_px, y_px, findings, pad=(top, right, bottom, left)
        )
        return parts, height
    else:
        room = max(0, (ctx.box_h_px or 0) - top - bottom)
        parts, height = _stack(
            style, primitive, ctx, inner_w, cuts, inner_x, inner_y, findings, room
        )
    return parts, height + top + bottom


def _layer(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    x_px: int,
    y_px: int,
    findings: list[Reason],
    *,
    pad: tuple[int, int, int, int] = (0, 0, 0, 0),
) -> tuple[list[Part], int]:
    """A layer in a box: its one picture mass fills the box, its stack stands inset.

    The box is the row a page shape solved. The picture is the layer's first picture
    child, measured at the box; the rest is one stack, measured in the box inset by the
    layer's padding and placed at its stated anchor, so an overlay never re-derives a
    floor from a frame.
    """
    pictures = [one for one in primitive.children if one.type == "picture"]
    rest = [one for one in primitive.children if one.type != "picture"]
    out: list[Part] = []
    for picture in pictures:
        part = leaf(style, picture, ctx, w_px, cuts, 0, findings)
        if part is None:
            continue
        out.append(copy_part(part, x_px=x_px, y_px=y_px, source=picture, entry=ctx.entry_index))
    top, right, bottom, _left = pad
    if pictures and ctx.box_h_px:
        # A ground covers its row: the art is cropped to the box, never drawn at its own
        # aspect and left to overflow the page (the hero's sky is 62% of the frame tall).
        # When the crop cannot fill the box at 1:1, the honest height caps it (the art-led
        # fallback) instead of stretching it past its pixels. A plate that states `anchor:
        # top` keeps its own measured height: a whole cover under the panel's head, with the
        # type on the ground below it (the koma panel, RULING-L2.7 catch 4).
        covered: list[Part] = []
        for part in out:
            if part.anchor == "top":
                covered.append(part)
                continue
            height = max(0, ctx.box_h_px - top - bottom)
            if ctx.hold_h_px:
                height = min(height, ctx.hold_h_px)
            # A row that states `fill` is a **field**, not a figure: it covers the box in both
            # directions and the padding insets the words on it, never the field itself — a ground
            # that left a strip of stock at its edge is the defect the owner refused (ADR-0134
            # §1.6, "a colour field is a poster, not a room"). Every other ground keeps the width
            # its own pixels measured, which is the art-led fallback and not a stretch.
            if part.source is not None and part.source.fill:
                covered.append(
                    copy_part(
                        part,
                        x_px=x_px,
                        y_px=y_px,
                        w_px=w_px,
                        height_px=ctx.box_h_px,
                    )
                )
                continue
            covered.append(copy_part(part, w_px=part.w_px, height_px=height))
        out = covered
    if rest:
        top, right, bottom, _left = pad
        # A plate that hangs at its own size (`picture_anchor: top`) is the box its stack
        # stands on, in BOTH directions: the type lands on the plate it names, not on the
        # column it was solved in. A hero column is wider than the plate its art allows at
        # the wall's height, and a spine measured to the column floated in the gutter beside
        # its own picture.
        hung = [part for part in out if part.anchor == "top"]
        plate_w = max((part.w_px for part in hung), default=0)
        plate_h = max((part.height_px for part in hung), default=0)
        if out and not hung:
            # G1: a layer whose art states no `anchor: top` still gives its words the art's own
            # box — the numeral and the cut-out stand on the plate they name, not on the column
            # it was solved in. A layer that states `top` keeps that plate (the shipped pages).
            plate_w = max((part.w_px for part in out), default=0)
            plate_h = max((part.height_px for part in out), default=0)
        inner_w = max(0, (plate_w or w_px) - pad[3] - right)
        box_h = plate_h or ctx.box_h_px
        inner_h = max(0, box_h - top - bottom) if box_h else 0
        stack_y = y_px + top
        if inner_h:
            # The row says where its words stand in the box: `start` is the top (a masthead
            # on a plate), `end` is the foot (a marquee's title over the art's lower edge).
            _first, stack_h = _place(
                style, rest, ctx, inner_w, cuts, x_px + pad[3], y_px + top, findings
            )
            if primitive.align_anchor == "end":
                stack_y = y_px + top + max(0, inner_h - stack_h)
            elif primitive.align_anchor == "center":
                stack_y = y_px + top + max(0, (inner_h - stack_h) // 2)
            parts, _height = _place(
                style, rest, ctx, inner_w, cuts, x_px + pad[3], stack_y, findings
            )
            out.extend(parts)
            return out, inner_h + top + bottom
        parts, height = _place(style, rest, ctx, inner_w, cuts, x_px + pad[3], stack_y, findings)
        out.extend(parts)
        return out, height + top + bottom
    tallest = max((part.y_px + part.height_px - y_px for part in out), default=0)
    return out, tallest


def _row(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    x_px: int,
    y_px: int,
    findings: list[Reason],
) -> tuple[list[Part], int]:
    """A row's children stand side by side, each at the width its shares give it.

    `align_items: end` stands every child's foot on the row's own foot (the box it was
    given, else the tallest child's), so two things of different heights hang from one
    line: two one-sheets of different aspects, a timetable's columns. `align_items:
    center` puts their middles on the row's middle, so the spare height is divided above
    and below the mass instead of hanging under one edge (the Anime diptych's wall).
    """
    gap = primitive.gap_px or 0
    placed: list[tuple[list[Part], int]] = []
    tallest = 0
    cursor = x_px
    for child, width in zip(
        primitive.children, widths_of(style, primitive, ctx, w_px, cuts), strict=True
    ):
        parts, height = _place(style, [child], ctx, width, cuts, cursor, y_px, findings)
        placed.append((parts, height))
        tallest = max(tallest, height)
        cursor += width + gap
    out = [part for parts, _height in placed for part in parts]
    if primitive.align_items in ("end", "center"):
        # The row's own foot is the baseline: the box it was given, else its tallest child.
        baseline = ctx.box_h_px or tallest
        divisor = 2 if primitive.align_items == "center" else 1
        out = [
            copy_part(part, y_px=part.y_px + max(0, baseline - height) // divisor)
            for parts, height in placed
            for part in parts
        ]
        return out, max(tallest, baseline)
    return out, tallest


def _flow(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    x_px: int,
    y_px: int,
    findings: list[Reason],
) -> tuple[list[Part], int]:
    """A flow's children stand side by side and wrap: a pairing line's title, kind, length."""
    gap = primitive.gap_px or 0
    row_gap = primitive.row_gap_px or 0
    lines: list[list[Part]] = [[]]
    for child in primitive.children:
        part = natural_part(style, child, ctx, cuts)
        if part is None:
            continue
        if part.w_px > w_px and child.type == "text":
            # A child whose words are wider than the flow wraps at the flow's width: measured
            # at that width it breaks into lines, and it stands on a line of its own. A pairing
            # title 349 px wide in a 306 px column is the case (the manager's review, round 12).
            wrapped = leaf(style, child, ctx, w_px, cuts, 0, findings)
            if wrapped is None:
                continue
            if lines[-1]:
                lines.append([])
            lines[-1].append(copy_part(wrapped, w_px=w_px))
            lines.append([])
            continue
        filled = sum(one.w_px for one in lines[-1]) + gap * len(lines[-1])
        if lines[-1] and filled + gap + part.w_px > w_px:
            lines.append([part])
        else:
            lines[-1].append(part)
    out: list[Part] = []
    y = y_px
    for index, line in enumerate(lines):
        if index:
            y += row_gap
        cursor = x_px
        for part in line:
            # A flow child's box is the measure it stands in, not the natural width of its
            # words: a long span (a pairing's title) is 349 px of text in a 306 px column, and
            # the plan's box must not leave the paper (lane C's 275 px out).
            out.append(copy_part(part, x_px=cursor, y_px=y, w_px=min(part.w_px, w_px)))
            cursor += part.w_px + gap
        y += max((part.height_px for part in line), default=0)
    return out, y - y_px


def _glue(primitive: StylePrimitive, frame_id: str = "a4") -> int:
    """The space the style puts above a part, for one frame."""
    glue = primitive.glue_for(frame_id)
    return glue.ideal_px if glue is not None else 0
