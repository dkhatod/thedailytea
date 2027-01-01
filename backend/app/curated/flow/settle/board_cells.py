"""The board's route: what a shelf prints, measured once, and where the packer puts it.

`flow/settle/pack_board.py` is pure — it owns no faces, pictures or page. This module is the
other half: it reads the material (each item's own picture, its title and its blurb),
measures the words at the widths the board may use, hands the packer a page, and turns the
boxes it answers with into parts.

Three things make the seam thin, and each is why a second desk needs a style row and not a module:

- **the material is measured by the renderer itself.** A cell block is drawn at each candidate width
  and its height summed, so the height the packer prices is the height the page prints. A measured
  table is the only thing that can be exact about a band's foot.
- **the picture's ceiling is the width the drawer would print**, asked of `picture_width` — the one
  function that already knows the pixel ladder (ADR-0094). The packer and the drawer therefore agree
  about what "no upscale" means instead of each holding half the rule.
- **the boxes the packer answers with are the boxes the cell block is placed in.** Nothing is
  re-flowed after the negotiation, so a band that fills the measure prints a band that fills it.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any

from app.curated.contracts.board import BoardBox, BoardEntry, BoardPlan, BoardRules
from app.curated.contracts.common import Reason
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Primitive as StylePrimitive
from app.curated.contracts.style import Style
from app.curated.typeset import Cut

from ..block_parts import BlockContext, Part
from ..branch_layout import _place as place
from ..picture_width import picture_width
from .pack_board import pack_page

#: How many widths a cell's words are measured at. The ladder is geometric: a band's width comes
#: from its height and a height comes from the rhythm, so the widths a page can ask for are spread
#: by ratio, not by pixel. Ten steps resolve a 646 px measure to under a pixel and cost one text
#: measurement per step per item.
_MEASURE_STEPS = 10


def _leaf_of(primitive: StylePrimitive, kind: str) -> StylePrimitive | None:
    """The first leaf of `kind` in a cell block, depth first: its picture, its title, its deck."""
    if primitive.type == kind:
        return primitive
    for child in primitive.children:
        found = _leaf_of(child, kind)
        if found is not None:
            return found
    return None


def _candidate_widths(measure: int, rules: BoardRules) -> tuple[int, ...]:
    """The widths a cell's words are measured at: the readable floor up to the whole measure."""
    floor = max(1, min(rules.min_cell_w, measure))
    step = (measure / floor) ** (1 / _MEASURE_STEPS) if measure > floor else 1.0
    widths = {measure}
    width = float(floor)
    for _ in range(_MEASURE_STEPS):
        widths.add(round(min(measure, width)))
        width *= step
    return tuple(sorted(widths))


def _cell_values(
    ctx: BlockContext, index: int, box: tuple[int, int, int, int]
) -> tuple[Mapping[str, Any], object, tuple[float, float] | None]:
    """One item's values, its picture and its focal point, from whichever scope the page states."""
    if ctx.cell_scope is not None:
        values, picture, focal = ctx.cell_scope(index, box)
        return values, picture, focal
    if ctx.entry_scope is not None:
        values, picture = ctx.entry_scope(index)
        return values, picture, None
    return ctx.values, ctx.picture, None


def _aspect(picture: object) -> float | None:
    """A picture's frame as `width / height`, the ratio the band's equation divides.

    `None` when the pixels are unstated: a board places pictures it can size, and a picture with no
    measured frame would have to be cropped or guessed, and this engine does neither.
    """
    capacity = of(picture).capacity  # type: ignore[arg-type]
    if capacity.px_w and capacity.px_h:
        return capacity.px_w / capacity.px_h
    return None


def _measured(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    width: int,
    cuts: Mapping[str, Cut],
    findings: list[Reason],
) -> tuple[int, int]:
    """The cell drawn at `width`: `(its foot, the picture's own foot)`.

    The words' height is the difference, because the packer adds the band's height itself: a cell
    whose `blocks` were its whole height would count the picture twice and a page would print two
    pictures where seven fit. `findings` is a scratch list here — a measurement states its reasons
    once, when the page prints, not once per candidate width.
    """
    scratch: list[Reason] = []
    parts, height = place(style, primitive.children, ctx, width, cuts, 0, 0, scratch)
    foot = max((part.y_px + part.height_px for part in parts), default=0)
    picture_foot = max(
        (part.y_px + part.height_px for part in parts if part.type == "picture"),
        default=0,
    )
    return max(int(height), int(foot)), picture_foot


def shelf_of(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    measure: int,
    cuts: Mapping[str, Cut],
    findings: list[Reason],
    *,
    rules: BoardRules,
) -> tuple[BoardEntry, ...]:
    """The items a board prints, as entries the packer reads: frame, ceiling and measured words.

    The cell's own block is what is measured, so the words the packer prices are the words the page
    draws — including every gap the style states between them. A picture with no measured frame is
    stated as such and the packer refuses it, with the rule that refused it.
    """
    picture_leaf = _leaf_of(primitive, "picture")
    start = primitive.entry or 0
    count = max(0, (ctx.entry_count or len(ctx.rows)) - start)
    widths = _candidate_widths(measure, rules)
    entries: list[BoardEntry] = []
    for offset in range(count):
        index = start + offset
        values, picture, focal = _cell_values(ctx, index, (0, 0, measure, 0))
        item_id = str(values.get("item.id") or values.get("entry.id") or index)
        inner = replace(
            ctx,
            values=values,
            picture=picture or ctx.picture,  # type: ignore[arg-type]
            entry_index=index,
            box_h_px=0,
            focal=focal,
        )
        aspect = _aspect(picture) if picture is not None else None
        ceiling = None
        if picture_leaf is not None and picture is not None:
            held = picture_width(style, picture_leaf, inner, measure, picture=picture)  # type: ignore[arg-type]
            ceiling = held or None
        entries.append(
            BoardEntry(
                item_id=item_id,
                order=index + 1,
                aspect=aspect,
                ceiling_w=ceiling,
                blocks={
                    width: max(
                        0,
                        (
                            lambda foot, picture_foot: (
                                foot - picture_foot - rules.block_gap_px
                            )  # the packer adds this air itself
                        )(*_measured(style, primitive, inner, width, cuts, findings)),
                    )
                    for width in widths
                },
            )
        )
    return tuple(entries)


def _required_leaves(node: StylePrimitive) -> list[StylePrimitive]:
    if node.children:
        return [leaf for child in node.children for leaf in _required_leaves(child)]
    if node.type == "picture":
        return [node]
    if node.type == "text" and "{item.title}" in (node.text or ""):
        return [node]
    return []


def _missing_required(primitive: StylePrimitive, drawn: Sequence[Part]) -> str | None:
    for leaf in _required_leaves(primitive):
        kind = "picture" if leaf.type == "picture" else "text"
        if not any(
            part.type == kind and (part.source is leaf or part.source is None) for part in drawn
        ):
            return "no_picture" if kind == "picture" else "no_title"
    return None


def shelf_parts(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    box: BoardBox,
    cuts: Mapping[str, Cut],
    x_px: int,
    y_px: int,
    findings: list[Reason],
    *,
    rules: BoardRules,
) -> tuple[list[Part], int, BoardPlan]:
    """One page of a board: the packer's boxes, drawn, and the plan that states every reason.

    The plan comes back as well as drawn, because the caller owns the page: a board that ends on
    air, that refuses a picture, or that continues on the next page is a fact about the edition and
    not a private detail of this function.
    """
    entries = shelf_of(style, primitive, ctx, box.w, cuts, findings, rules=rules)
    plan = pack_page(entries, box, rules)
    coverage = ctx.coverage
    if coverage is not None:
        coverage.reported = True
    by_id = {entry.item_id: entry for entry in entries}
    parts: list[Part] = []
    for cell in plan.cells:
        entry = by_id.get(cell.item_id)
        if entry is None:
            reason = Reason(
                kind="layout",
                code="board.unplaced",
                params={"item": cell.item_id, "why": "foreign"},
            )
            findings.append(reason)
            if coverage is not None:
                coverage.refused.append(reason)
            continue
        index = entry.order - 1
        values, picture, focal = _cell_values(
            ctx, index, (cell.x + x_px, cell.y + y_px, cell.w, cell.h_px)
        )
        # The cell's box is the picture's own box, and the words were measured *under* it: the
        # page-column rule that keeps a picture from eating its column's words
        # (`figure.page_share`) would price the same words twice here and shrink the picture
        # inside a box the negotiation already sized. The board states zero, and the picture
        # prints at the width the band found.
        inner = replace(
            ctx,
            values=values,
            picture=picture or ctx.picture,  # type: ignore[arg-type]
            entry_index=index,
            box_h_px=0,
            focal=focal,
        )
        drawn, _height = place(
            style,
            primitive.children,
            inner,
            cell.w,
            cuts,
            x_px + cell.x,
            y_px + cell.y,
            findings,
        )
        missing = _missing_required(primitive, drawn)
        if missing is not None:
            reason = Reason(
                kind="layout",
                code="board.unplaced",
                params={"item": cell.item_id, "why": missing},
            )
            findings.append(reason)
            if coverage is not None:
                coverage.refused.append(reason)
            continue
        parts.extend(replace(part, item_id=cell.item_id) for part in drawn)
        if coverage is not None:
            coverage.accepted.append(cell.item_id)
    findings.extend(plan.reasons)
    if coverage is not None:
        coverage.refused.extend(r for r in plan.reasons if r.code == "board.unplaced")
    height = max((cell.bottom for cell in plan.cells), default=0)
    return parts, height, plan


__all__ = ["shelf_of", "shelf_parts"]
