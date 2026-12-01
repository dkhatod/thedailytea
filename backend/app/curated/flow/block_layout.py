"""Compose block primitives into measured layouts."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import Picture
from app.curated.contracts.form_route import passes_predicate
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Primitive as StylePrimitive
from app.curated.contracts.style import Style
from app.curated.typeset import Cut

from . import koma
from .blocks import BlockContext, Part, leaf, marks, picture_width
from .errors import FlowError
from .leadfit import LEAD_HEAD_BLOCKS, fit_lead_head
from .marks import marks_width

#: A width no line reaches, so a flow child is measured at the width of its own words.
_NATURAL_PX = 10_000


@dataclass(frozen=True)
class RenderResult:
    """What one block measured: its parts, the rows it could not place, and its reasons.

    A block never paginates and never drops what it cannot fit: it reports, and the page
    (or the recipe) decides. `unplaced` counts the list rows a repeat could not stand on
    this box, and `findings` states every limit it met as a structured reason.
    """

    parts: list[Part] = field(default_factory=list)
    unplaced: int = 0
    findings: tuple[Reason, ...] = ()


def render_primitives(
    style: Style,
    primitives: Sequence[StylePrimitive],
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    *,
    box: tuple[int, int, int, int] | None = None,
    findings: list[Reason] | None = None,
) -> RenderResult:
    """Measure a run of primitives, optionally inside a stated box (a page shape's row).

    `box` is `(x, y, w, h)`: the row a shape solved. The width is the measure; the height
    is what a native row may take, so a picture or a rule that fills it knows its room.
    No box is the block's own measure at the page origin, which is every caller before L2.
    `findings` (when the caller collects them) takes every reason the parts stated, so a
    page shape records an absent fact or a cut word; without it the reasons stay local.
    """
    x_px, y_px, room_px = (box[0], box[1], box[2]) if box is not None else (0, 0, w_px)
    if box is not None and box[3]:
        ctx = replace(ctx, box_h_px=box[3])
    stated: list[Reason] = []
    parts, _height = _place(style, primitives, ctx, room_px, cuts, x_px, y_px, stated)
    if findings is not None:
        findings.extend(stated)
    if stated and not any(part.finding is not None for part in parts):
        # The part that could not fill its slot printed nothing (its words were all slots), so
        # the reason rides the block's first part: the page still says what it could not print.
        parts = [replace(parts[0], finding=stated[0]), *parts[1:]] if parts else parts
    return RenderResult(parts=parts, findings=tuple(stated))


@fit_lead_head
def render(
    style: Style,
    block_name: str,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    *,
    box: tuple[int, int, int, int] | None = None,
) -> list[Part]:
    """The block's parts in reading order, each measured at `w_px` (or its column of a row)."""
    if block_name in LEAD_HEAD_BLOCKS:
        ctx = replace(ctx, omit_empty_deck_gap=True)
    block = style.blocks.get(block_name)
    if block is None:
        raise FlowError(f"the style has no block `{block_name}`")
    result = render_primitives(style, block.primitives, ctx, w_px, cuts, box=box)
    return _opened(result.parts) if ctx.open else result.parts


def height_of(parts: Sequence[Part]) -> int:
    """A block's height: the deepest bottom any of its parts reaches."""
    return max((part.y_px + part.height_px for part in parts), default=0)


def leaves(primitives: Sequence[StylePrimitive]) -> Iterator[StylePrimitive]:
    """The primitives that draw something, in reading order, through stacks and rows."""
    for primitive in primitives:
        if primitive.type in ("stack", "row", "flow"):
            yield from leaves(primitive.children)
        else:
            yield primitive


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
                    code="fact.cell.absent",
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
        if primitive.entry is not None and ctx.entry_scope is not None:
            # A row that states `entry: 1` prints the second show, and everything under
            # it: one field instead of a `slot` mode, so a three-show page is three rows.
            values, picture = ctx.entry_scope(primitive.entry)
            ctx = replace(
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
            parts, height = _padded(style, primitive, ctx, w_px, cuts, x_px, top, findings)
        elif primitive.type == "stack":
            parts, height = _place(style, primitive.children, ctx, w_px, cuts, x_px, top, findings)
        elif primitive.type == "row":
            parts, height = _row(style, primitive, ctx, w_px, cuts, x_px, top, findings)
        elif primitive.type == "flow":
            parts, height = _flow(style, primitive, ctx, w_px, cuts, x_px, top, findings)
        elif primitive.type == "repeat":
            parts, height = _repeat(style, primitive, ctx, w_px, cuts, top, x_px, findings)
        elif primitive.type == "layer":
            parts, height = _layer(style, primitive, ctx, w_px, cuts, x_px, top, findings)
        else:
            part = leaf(style, primitive, ctx, w_px, cuts, glue, findings)
            if part is None:
                # A part that printed nothing still states where the next one starts: the
                # glue is the space between its neighbours, not the part's own height. Keeping
                # it is what holds the style's 12 px under a column picture when the source
                # states no series (the owner's r9 pp14-15: picture bottom met the title at 0).
                if not (ctx.omit_empty_deck_gap and primitive.text == "{item.deck}"):
                    advance += glue
                continue
            parts = [
                replace(
                    part,
                    x_px=x_of(part, x_px, w_px),
                    y_px=top,
                    source=primitive,
                    entry=ctx.entry_index,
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
        parts, height = _place(
            style, primitive.children, ctx, inner_w, cuts, inner_x, inner_y, findings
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
        out.append(replace(part, x_px=x_px, y_px=y_px, source=picture, entry=ctx.entry_index))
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
            covered.append(replace(part, w_px=part.w_px, height_px=height))
        out = covered
    if rest:
        top, right, bottom, _left = pad
        # A plate that hangs at its own size (`picture_anchor: top`) is the box its stack
        # stands on, in BOTH directions: the type lands on the plate it names, not on the
        # column it was solved in. A hero column is wider than the plate its art allows at
        # the wall's height, and a spine measured to the column floated in the gutter beside
        # its own picture.
        plate_w = max((part.w_px for part in out if part.anchor == "top"), default=0)
        inner_w = max(0, (plate_w or w_px) - pad[3] - right)
        plate_h = max((part.height_px for part in out if part.anchor == "top"), default=0)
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
    line: two one-sheets of different aspects, a timetable's columns.
    """
    gap = primitive.gap_px or 0
    placed: list[tuple[list[Part], int]] = []
    tallest = 0
    cursor = x_px
    for child, width in zip(
        primitive.children, _widths(style, primitive, ctx, w_px, cuts), strict=True
    ):
        parts, height = _place(style, [child], ctx, width, cuts, cursor, y_px, findings)
        placed.append((parts, height))
        tallest = max(tallest, height)
        cursor += width + gap
    out = [part for parts, _height in placed for part in parts]
    if primitive.align_items == "end":
        # The row's own foot is the baseline: the box it was given, else its tallest child.
        baseline = ctx.box_h_px or tallest
        out = [
            replace(part, y_px=part.y_px + max(0, baseline - height))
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
        part = _natural(style, child, ctx, cuts)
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
            lines[-1].append(replace(wrapped, w_px=w_px))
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
            out.append(replace(part, x_px=cursor, y_px=y, w_px=min(part.w_px, w_px)))
            cursor += part.w_px + gap
        y += max((part.height_px for part in line), default=0)
    return out, y - y_px


def _widths(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
) -> list[int]:
    """Each child's width: its share, its own drawn width, or an equal part of the rest.

    A share of zero takes a part of what the fixed shares and the gaps leave, which is how a
    `1fr` column is written: `"shares": [20, 0]` is the note's number column and its words
    (page kit §5, the margin note). A child that is a picture states its width in the block -
    `flow.js`'s wide notice is `<w>px minmax(0, 1fr)` where `w` moves with the edition's
    scale - so a picture is drawn at its own slot's width and the words take what is left.
    """
    count = len(primitive.children)
    gap = primitive.gap_px or 0
    room = max(w_px - gap * (count - 1), 0)
    shares = primitive.shares_for(ctx.frame_id)
    if shares is None:
        fixed = [
            picture_width(style, child, ctx, room) if child.type == "picture" else 0
            for child in primitive.children
        ]
        if not any(fixed):
            return [room // count] * count
        # A row is a pair: two things beside each other share it, so a picture never takes
        # more than its half of the room the gap leaves. Art that wants more than its words
        # stands above them instead (a stack, as `flow.js`'s card draws wide art).
        sharing = sum(1 for width in fixed if not width)
        cap = room // (sharing + 1)
        fixed = [min(width, cap) for width in fixed]
        rest = max(room - sum(fixed), 0) // max(sharing, 1)
        return [width or rest for width in fixed]
    fitted = [
        _natural_width(style, child, ctx, cuts, room) if share == "fit" else 0
        for child, share in zip(primitive.children, shares, strict=True)
    ]
    fixed = sum(share for share in shares if share != "fit" and share != 0)
    flexible = sum(1 for share in shares if share == 0)
    rest = max(room - fixed - sum(fitted), 0) // max(flexible, 1)
    widths: list[int] = []
    for child, share in zip(primitive.children, shares, strict=True):
        if share == "fit":
            widths.append(_natural_width(style, child, ctx, cuts, room))
        elif share == 0:
            widths.append(rest)
        else:
            widths.append(share)
    return widths


def _natural_width(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    cuts: Mapping[str, Cut],
    room_px: int,
) -> int:
    """A child's own width, for a row's `fit` share: a picture's slot, a marks row's marks.

    A text child is measured at its own words (the width its longest line takes), which is
    what a row's `fit` asks for. Nothing is wider than the room the row has.
    """
    if primitive.type == "picture":
        return min(picture_width(style, primitive, ctx, room_px), room_px)
    if primitive.type == "marks":
        _filled, of = marks(ctx)
        return min(marks_width(of), room_px)
    part = _natural(style, primitive, ctx, cuts) if primitive.type == "text" else None
    if part is None:
        return 0
    return min(part.w_px, room_px)


def _natural(
    style: Style, primitive: StylePrimitive, ctx: BlockContext, cuts: Mapping[str, Cut]
) -> Part | None:
    """One flow child, measured on no line at all: its own width, from its own words."""
    if primitive.type not in ("text", "marks"):
        raise FlowError(f"a flow may hold text or marks, not a `{primitive.type}`")
    part = leaf(style, primitive, ctx, _NATURAL_PX, cuts, 0, [])
    if part is None:
        return None
    return replace(part, w_px=max((line.width_px for line in part.lines), default=0))


def _opened(parts: Sequence[Part]) -> list[Part]:
    """A block that opens its column: drop its top rule and the space above it (§7.3)."""
    if not parts:
        return []
    top = min(part.y_px for part in parts)
    first = next(part for part in parts if part.y_px == top)
    if first.type == "rule":
        drop = first.y_px + first.height_px
        rest = [part for part in parts if part is not first]
    else:
        drop = first.glue_px
        rest = list(parts)
    return [replace(part, y_px=part.y_px - drop) for part in rest]


def _glue(primitive: StylePrimitive, frame_id: str = "a4") -> int:
    """The space the style puts above a part, for one frame."""
    glue = primitive.glue_for(frame_id)
    return glue.ideal_px if glue is not None else 0
