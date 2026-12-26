"""Writing a page: the measured parts an item holds, as the primitives the reader draws.

A column is a run of items; an item is a run of parts. This module is the one place the two
are turned into the page plan's primitives, at the coordinates the pour gave them, with the
tone, the cut and the group the plan names them by (interface item 5).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from app.curated.contracts.common import Box
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Frame

from .block_parts import Part
from .columns import Item
from .pick_and_crop import shot_fit
from .placement_errors import FlowError


class _NoItem:
    """A head part belongs to no column item: it names no block and no note."""

    item_id = None
    group_id = None
    note_n = None
    block_kind = None
    block_index = None


_NO_ITEM = _NoItem()


def column_primitives(
    placed: Sequence[Item],
    x_px: int,
    top_px: int,
    w_px: int,
    *,
    trim: Trim | None = None,
    outer: Sequence[str] = (),
) -> tuple[list[Primitive], int]:
    """One column's primitives, and the deepest y they reach.

    Consecutive lines of one paragraph become one primitive: a run of lines is the unit
    that stacks at `y_px + i * line_px` (interface item 5). An item with parts (a heading,
    a quote, a card) writes one primitive per part, at the offsets its glue and heights set.
    `outer` names the trim edges this column stands against: a part that claims the `outer` edge
    runs out to them (a jut leaves the column by the margin that is its own).
    """
    primitives: list[Primitive] = []
    y = top_px
    run: list[Item] = []
    for item in (*placed, None):
        if item is not None and item.kind == "line":
            run.append(item)
            continue
        if run:
            primitives.append(_text_primitive(run, x_px, y, w_px))
            y += sum(one.height_px for one in run)
            run = []
        if item is None:
            break
        if item.kind == "gap":
            y += item.height_px
            continue
        written, _ = item_primitives(item, x_px, y, w_px, trim=trim, outer=outer)
        primitives.extend(written)
        y += item.height_px
    return primitives, y


def owned_fields(primitive: Primitive, fields: dict[str, object]) -> dict[str, object]:
    """The copied fields, with a picture's owner bound to the item the copy names."""
    if primitive.type == "picture" and fields.get("item_id") is not None:
        return {"picture_item_id": fields["item_id"], **fields}
    return fields


def parts_primitives(
    parts: Sequence[Part],
    x_px: int,
    top_px: int,
    w_px: int,
    *,
    item: Item | _NoItem = _NO_ITEM,
    trim: Trim | None = None,
    outer: Sequence[str] = (),
) -> tuple[list[Primitive], int]:
    """A block's parts as primitives, at the places the block measured them.

    A block lays its parts out itself (`blocks._place`): a row's parts stand side by side,
    a note's number column sits beside its words. This writer copies those offsets, so the
    page cannot disagree with the height the block was measured at. It returns the
    primitives and the deepest y they reach.
    """
    out = [_claimed(part, item, x_px, top_px, w_px, trim, outer) for part in parts]
    deepest = max((part.y_px + part.height_px for part in parts), default=0)
    return out, top_px + deepest


def _claimed(
    part: Part,
    item: Item | _NoItem,
    x_px: int,
    top_px: int,
    w_px: int,
    trim: Trim | None,
    outer: Sequence[str] = (),
) -> Primitive:
    """One part's primitive, its box run out to the trim edges the part claims."""
    x, y, w = x_px + part.x_px, top_px + part.y_px, part.w_px or w_px
    if not part.bleed:
        return _part_primitive(part, item, x, y, w)
    edges = [edge for one in part.bleed for edge in (outer if one == "outer" else (one,))]
    x, y, w, h = claim_bleed((x, y, w, part.height_px), edges, trim)
    return _part_primitive(replace(part, w_px=w, height_px=h), item, x, y, w)


def item_primitives(
    item: Item,
    x_px: int,
    top_px: int,
    w_px: int,
    *,
    trim: Trim | None = None,
    outer: Sequence[str] = (),
) -> tuple[list[Primitive], int]:
    """An unbreakable item's parts as primitives, named the way the plan names it."""
    out, depth = parts_primitives(item.parts, x_px, top_px, w_px, item=item, trim=trim, outer=outer)
    if out:
        # The block is named once, on the part that starts it (contract, `BlockRef`), and so
        # is the note it prints: a note's run is one note, however many parts it takes.
        out[0] = out[0].model_copy(
            update={"block_index": item.block_index, "line_index": item.first_line}
        )
        for index in range(1, len(out)):
            out[index] = out[index].model_copy(update={"note_n": None})
    return out, depth


#: The page's trim: its width and height in px, where a bleed runs to.
Trim = tuple[int, int]


def claim_bleed(
    box: tuple[int, int, int, int], edges: Sequence[str], trim: Trim | None
) -> tuple[int, int, int, int]:
    """Run a box `(x, y, w, h)` out to the trim edges it claims; the opposite edges stay put.

    The one place a bleed's geometry lives (GAP-22). `left` and `head` move the box's near edge
    to 0, `right` and `foot` move its far edge to the trim: a part claiming `left` and `right`
    spans the page whatever width its block measured. No claim, or no trim, is the box as
    measured, so every page that states no bleed prints exactly as before. The picture's shot
    is fitted to the box this returns, so a claim can never amputate a measured subject.
    """
    if not edges or trim is None:
        return box
    width, height = trim
    x, y, w, h = box
    right, foot = x + w, y + h
    if "left" in edges:
        x = 0
    if "right" in edges:
        right = width
    if "head" in edges:
        y = 0
    if "foot" in edges:
        foot = height
    return x, y, right - x, foot - y


def outer_edges(number: int, count: int) -> tuple[str, ...]:
    """The trim edges column `number` (1-based) of `count` stands against.

    The first column stands against the left edge and the last against the right, so a lone
    column (the phone) stands against both. A middle column stands against neither, and a part
    claiming `outer` there stays in its column: the margin it would leave by is not its own.
    """
    return tuple(
        edge for edge, stands in (("left", number == 1), ("right", number == count)) if stands
    )


def _pixel(value: float) -> int:
    """A page coordinate as the plan states it: a whole pixel, never a half."""
    return int(value + 0.5)


def _part_primitive(part: Part, item: Item | _NoItem, x_px: int, y_px: int, w_px: int) -> Primitive:
    """One measured part as the primitive the reader draws.

    A part that stands in a head names itself when the block stamped it (a spanning notice
    head names the item it prints); a part of a column item is named by the item.

    A box item's **text** states the body block it prints, exactly as a line run does
    (`_text_primitive`): a display quote is that kind under a rule, and the critic cannot judge
    how many a page shows without it (`critic.rules.membership.quotes`).
    """
    # A page coordinate is a whole pixel; a type size may be a half (the sheet's 10.5 label,
    # 13.5 byline), so only the geometry rounds here and the plan keeps the size it was set in.
    common = {
        "x_px": _pixel(x_px),
        "y_px": _pixel(y_px),
        "w_px": _pixel(part.w_px or w_px),
        "h_px": _pixel(part.height_px),
        "tone": part.tone,
        "item_id": (part.line_ids[0] if part.line_ids else None) or part.item_id or item.item_id,
        "open_item_id": part.open_item_id,
        "group_id": part.group_id or item.group_id,
        "note_n": part.note_n if part.note_n is not None else item.note_n,
        "numbers": list(part.numbers),
    }
    if part.type == "picture":
        scale = part.picture_scale
        if part.picture is not None and scale is not None:
            # The plate's law at the box it is finally poured at: a picture measured for one width
            # and drawn at another keeps its own rectangle inside the box (the spare is stated as
            # air), so no measured subject is ever amputated by a width the layout changed later.
            fitted, air = shot_fit(
                part.picture,
                Box(_pixel(x_px), _pixel(y_px), _pixel(common["w_px"]), _pixel(common["h_px"])),
            )
            if air is not None:
                common["x_px"], common["y_px"] = _pixel(fitted.x), _pixel(fitted.y)
                common["w_px"], common["h_px"] = _pixel(fitted.w), _pixel(fitted.h)
                scale = scale.model_copy(update={"fit": "whole", "reasons": (*scale.reasons, air)})
        return Primitive(
            type="picture",
            role="picture",
            alt=part.alt,
            src=part.src,
            credit=part.credit,
            picture_digest=part.picture_digest,
            picture_placeholder=part.picture_placeholder,
            play=part.play,
            badge=part.badge,
            picture_item_id=part.picture_item_id,
            picture_scale=scale,
            picture_rendition=part.picture_rendition,
            # **The clip the part resolved reaches the page.** `blocks._with_clip` resolves the
            # row's (or the move's) clip against the picture's offers and stores it on the part's
            # drawn record; without this line the plan carried `clip: null` for every picture, so
            # a measured matte could be chosen, priced and refused by nothing — and never printed.
            clip=part.drawn.clip if part.drawn is not None else None,
            anchor=part.anchor,
            **common,
        )
    if part.type == "rule":
        return Primitive(type="rule", role="rule", alt=part.alt, **common)
    if part.type == "marks":
        return Primitive(
            type="marks",
            role="marks",
            marks_filled=part.marks_filled,
            marks_of=part.marks_of,
            **common,
        )
    if part.type == "shape":
        # A block shape's measured marks (`Drawn.shape`, `contracts/block_language`'s
        # `ShapeGeometry`) are the reader's `shape` primitive (ADR-0122 item 1). Without this
        # branch the part fell through to the text writer below and printed an empty box: the
        # language stated a shape and the plan carried none of its geometry.
        #
        # A part that says it is a shape and holds no mark is a bug in the part, not a page: it
        # would draw nothing and say nothing. It is refused by name, so the block and the part
        # that made it are the finding (FD1b's review, 2 Dec).
        if part.drawn is None or not part.drawn.shape:
            raise FlowError(
                "a shape part states no geometry: it draws nothing and names no identity "
                f"(role {part.role!r}, group {part.group_id!r})"
            )
        return Primitive(type="shape", role=part.role, shape=list(part.drawn.shape), **common)
    if part.type == "rows":
        return Primitive(
            type="rows",
            role="row",
            cut=part.cut,
            size_px=part.size_px,
            line_px=part.line_px,
            lines=list(part.lines),
            align=part.align,
            **common,
        )
    return Primitive(
        type="text",
        role=part.role,
        kind=item.block_kind,
        block_index=item.block_index,
        cut=part.cut,
        size_px=part.size_px,
        line_px=part.line_px,
        caps=part.caps,
        tracking_px=part.tracking_px,
        initial_lines=part.initial_lines,
        initial_text=part.initial_text,
        initial_w_px=part.initial_w_px,
        initial_font_px=part.initial_font_px,
        lines=list(part.lines),
        align=part.align,
        alt=part.alt,
        **common,
    )


def _text_primitive(items: Sequence[Item], x_px: int, y_px: int, w_px: int) -> Primitive:
    """One text primitive: the lines of one paragraph run, in this column."""
    first = items[0]
    return Primitive(
        type="text",
        x_px=x_px,
        y_px=y_px,
        w_px=w_px,
        h_px=sum(item.height_px for item in items),
        role=first.role,
        tone=first.tone,
        cut=first.cut,
        size_px=first.size_px,
        line_px=first.line_px,
        initial_lines=first.initial_lines,
        initial_text=first.initial_text,
        initial_w_px=first.initial_w_px,
        initial_font_px=first.initial_font_px,
        end_mark=next((item.end_mark for item in items if item.end_mark is not None), None),
        lines=[line for item in items for line in item.lines],
        kind=first.block_kind,
        block_index=first.block_index,
        line_index=first.first_line,
        item_id=first.item_id,
        group_id=first.group_id,
    )


def head_primitives(head: Sequence[Part], frame: Frame, top: int) -> list[Primitive]:
    """The head's parts, at the content's left edge, each where its block put it."""
    trim = (frame.width_px, frame.height_px)
    return [_claimed(part, _NO_ITEM, frame.margin_left_px, top, part.w_px, trim) for part in head]


def rule_primitive(frame: Frame, y_px: int) -> Primitive:
    """The rule between two sections on one page (§7.2)."""
    return Primitive(
        type="rule",
        x_px=frame.margin_left_px,
        y_px=y_px,
        w_px=frame.content_px,
        h_px=1,
        role="rule",
    )
