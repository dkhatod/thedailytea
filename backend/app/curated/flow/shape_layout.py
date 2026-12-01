"""Solve a page shape's rows and measure each row's block into its box (L2.3).

A shape is a `Block` whose root primitive is `regions` (ADR amendment 28). Some of it is
data — the frame box, a row's height rule, a row's padding, the type cell; the solve and
the measuring are procedure, and they are the one compiler (`block_layout`). So a new
page shape is a row, and a new element is a new use of ground, picture, type, numeral,
rule or repeat.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

from app.curated.contracts.block_language import Primitive as StylePrimitive
from app.curated.contracts.block_language import RegionHeight
from app.curated.contracts.common import Reason
from app.curated.contracts.facts import Picture
from app.curated.contracts.form_route import passes_predicate
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Block, Frame
from app.curated.typeset import Cut

from .block_layout import RenderResult, height_of, render_primitives
from .blocks import BlockContext, Part, Slots
from .composition_effects import compile_effects
from .composition_types import Scene
from .errors import FlowError

#: Room the folio needs below the lowest row, in pixels (page kit §2).
CREDIT_ROOM_PX = 46
FOLIO_ROOM_PX = 26


@dataclass(frozen=True)
class Row:
    """One solved row: the region, its box, and the room it took."""

    region: StylePrimitive
    x_px: int
    y_px: int
    w_px: int
    h_px: int


@dataclass(frozen=True)
class ShapeResult:
    """A shape's plan primitives, the list rows it could not place, and its reasons."""

    primitives: list[Primitive] = field(default_factory=list)
    unplaced: int = 0
    findings: tuple[Reason, ...] = ()
    rows: tuple[Row, ...] = ()
    """The solved rows, so a design-time read-out (the shape sheet) prints what was placed."""


def box_of(frame: Frame, kind: str | None) -> tuple[int, int, int, int]:
    """The box a shape stands on: the art area, or the content measure.

    Both are data the frame states: the art box is the frame width by the room above the
    folio and the credit line, the content box is the measure the body text stands in.
    """
    if kind == "content":
        return (
            frame.margin_left_px,
            frame.margin_top_px,
            frame.content_px,
            frame.height_px - frame.margin_top_px - frame.margin_bottom_px,
        )
    height = frame.height_px - frame.folio_bottom_px - max(FOLIO_ROOM_PX, CREDIT_ROOM_PX)
    return 0, 0, frame.width_px, height


def solve(
    regions: Sequence[StylePrimitive],
    box: tuple[int, int, int, int],
    gap_px: int,
    native: Mapping[int, int],
    findings: list[Reason],
    *,
    frame_id: str = "a4",
    facts: Mapping[str, object] | None = None,
) -> list[Row]:
    """Stack the rows down the box: the native rows measure, the shares take, the fills share.

    `native` holds each native row's measured height. A region states `share` of the box,
    a `fill` weight of the room the named rows leave, or `native`; `min_px`/`max_px` clamp
    any of the three. The last rule is the page's one failure: room left over with no fill
    region is air, and the page states `fit.shape_short`.
    """
    glues = [glue_of(region, frame_id) for region in regions]
    # An overlay takes no room; the native heights stay keyed by the shape's own order.
    # A row whose `requires` is not met is dropped before the solve, so its room goes to the
    # fill siblings and the page states it (no row ever says "if").
    indexed = [
        (index, region)
        for index, region in enumerate(regions)
        if not region.overlay and _passes(region, facts, findings)
    ]
    regions = [region for _index, region in indexed]
    glues = [_glue(region, frame_id) for region in regions]
    room = box[3] - sum(glues)
    fixed: list[int] = []
    for index, region in indexed:
        height = region.height
        if height is None:
            raise FlowError("a page shape's region states its height")
        if height.native:
            fixed.append(_clamp(native.get(index, 0), height))
        elif height.share is not None:
            fixed.append(_clamp(round(box[3] * height.share), height))
        else:
            fixed.append(0)
    weights = sum(
        region.height.fill for region in regions if region.height and not region.height.native
    )
    left = room - sum(fixed)
    solved: list[int] = []
    for region, reserved in zip(regions, fixed, strict=True):
        height = region.height
        if height is None:
            raise FlowError("a page shape's region states its height")
        if not height.native and height.share is None:
            share = round(left * height.fill / weights) if weights else 0
            solved.append(_clamp(share, height))
        else:
            solved.append(reserved)
    leftover = room - sum(solved)
    if leftover > 0 and not weights:
        findings.append(
            Reason(
                kind="limit",
                code="fit.shape_short",
                params={
                    "region_last": str(regions[-1].id) if regions else "none",
                    "px": leftover,
                },
            )
        )
    return [
        Row(
            region=region,
            x_px=box[0],
            y_px=box[1] + sum(solved[:index]) + sum(glues[: index + 1]),
            w_px=box[2],
            h_px=height,
        )
        for index, (region, height) in enumerate(zip(regions, solved, strict=True))
    ]


def measure_native(
    scene: Scene,
    regions: Sequence[StylePrimitive],
    box: tuple[int, int, int, int],
    cuts: Mapping[str, Cut],
    values_for: Callable[[int], Slots],
) -> dict[int, int]:
    """Each native row's own height: its block, measured at the row's width and padding."""
    out: dict[int, int] = {}
    cursor = box[1]
    frame_id = scene.frame.frame_id
    for index, region in enumerate(regions):
        height = region.height
        if height is None or not height.native:
            continue
        x_px, w_px = _inner(box, region, frame_id)
        parts = _region_parts(scene, region, x_px, cursor, w_px, box[3], cuts, values_for)
        out[index] = max(0, height_of([one for one, _row in parts]) - cursor)
        cursor += out[index] + glue_of(region, frame_id)
    return out


def render_shape(
    scene: Scene,
    block: Block,
    cuts: Mapping[str, Cut],
    values_for: Callable[[int], Slots],
) -> ShapeResult:
    """One page shape: rows solved, each region's rows measured and effects compiled."""
    root = block.primitives[0]
    if root.type != "regions":
        raise FlowError("a page shape's root is `regions`")
    findings: list[Reason] = []
    left, top, width, height = box_of(scene.frame, root.box)
    box = (left, top, width, height)
    primitives: list[Primitive] = []
    if root.tone is not None:
        # A shape that states a tone stands on its own field: the whole frame, behind
        # every row, carrying the show's chord and the one bleed mark (it is a page
        # property, not a row, so it is drawn before the solve and never takes room).
        field = Primitive(
            type="rule",
            x_px=0,
            y_px=0,
            w_px=scene.frame.width_px,
            h_px=scene.frame.height_px,
            role="ground",
            tone=root.tone,
            group_id="sky:colour_field",
        )
        primitives.extend(_compiled(scene, _as_part(field, root), root))
    native = measure_native(scene, root.children, box, cuts, values_for)
    rows = solve(
        root.children, box, root.gap_px or 0, native, findings, frame_id=scene.frame.frame_id
    )
    unplaced = 0
    for row in rows:
        x_px, w_px = _inner(box, row.region, scene.frame.frame_id)
        for part, source in _region_parts(
            scene, row.region, x_px, row.y_px, w_px, row.h_px, cuts, values_for
        ):
            primitives.extend(_compiled(scene, part, source))
        if not row.region.children:
            findings.append(
                Reason(kind="limit", code="fit.region_empty", params={"region": str(row.region.id)})
            )
    for region in [one for one in root.children if one.overlay]:
        # A crossing mass is drawn after every row, at the page box, so the rows it stands
        # over never paint on it (r7's numeral crosses the hero's foot into the band below).
        pads = region.pads_for(scene.frame.frame_id)
        for part, source in _region_parts(
            scene,
            region,
            left + pads[3],
            top + pads[0],
            max(0, width - pads[3] - pads[1]),
            height,
            cuts,
            values_for,
        ):
            primitives.extend(_compiled(scene, part, source))
    return ShapeResult(
        primitives=primitives, unplaced=unplaced, findings=tuple(findings), rows=tuple(rows)
    )


def _as_part(plan: Primitive, source: StylePrimitive) -> Part:
    """A plan primitive as the part the effect step reads (the page's own field)."""
    return Part(
        type=plan.type,  # type: ignore[arg-type]
        role=plan.role,
        tone=plan.tone,
        cut="",
        size_px=0,
        line_px=0,
        x_px=plan.x_px,
        y_px=plan.y_px,
        w_px=plan.w_px,
        height_px=plan.h_px,
        group_id=plan.group_id,
        source=source,
    )


def _compiled(scene: Scene, part: Part, source: StylePrimitive) -> list[Primitive]:
    """One measured part as a plan primitive, with its own row's effects and entry."""
    entry = _entry_of(scene, part.entry)
    drawn = compile_effects(
        source,
        part,
        style=scene.style,
        direction=scene.direction,
        frame=scene.frame,
        entry=entry,
        token=_token(scene),
    )
    changes: dict[str, object] = {}
    if entry is not None:
        if drawn.picture_item_id is None and drawn.type == "picture":
            # The row's own entry owns the picture it draws, so the desk's list knows this
            # show's art is already on the page and never prints it twice.
            changes["picture_item_id"] = entry.entry_id
        group = drawn.group_id or ""
        if "{entry}" in group:
            group = group.replace("{entry}", entry.series_id or entry.entry_id)
            changes["group_id"] = group
        if group.startswith("franchise:") and drawn.role == "title":
            # The franchise id keeps its own colons (`anilist:195516`); the group may end
            # with the part it marks (`:title`, `:numeral`, `:meta`), which is not an id.
            rest = group[len("franchise:") :].split(":")
            if rest and rest[-1] in ("title", "numeral", "meta"):
                rest = rest[:-1]
            changes.setdefault("franchise_id", ":".join(rest))
    if (
        drawn.slot is None
        and scene.slot in ("lead", "follower", "index")
        and drawn.role != "rule"
        and (drawn.role != "ground" or part.entry)
    ):
        # The shape's rows are the page's lead (or the band it draws); the drawers said this
        # in a call argument, the composition states it once on its scene. The hero's own
        # ground states no slot (its scrim side is the palette's); a band's ground does.
        changes["slot"] = "follower" if part.entry else scene.slot
    return [drawn.model_copy(update=changes) if changes else drawn]


def _resolved(primitive: StylePrimitive, frame_id: str) -> StylePrimitive:
    """The row with its frame cells resolved, so the one compiler reads plain numbers."""
    update: dict[str, object] = {}
    if isinstance(primitive.pad_px, dict):
        update["pad_px"] = primitive.pads_for(frame_id)
    if isinstance(primitive.glue, dict):
        update["glue"] = primitive.glue_for(frame_id)
    if primitive.children:
        update["children"] = [_resolved(child, frame_id) for child in primitive.children]
    return primitive.model_copy(update=update) if update else primitive


def _scoped(
    scene: Scene,
    values_for: Callable[[int], Slots],
    index: int,
    source: str | None = None,
) -> tuple[Slots, Picture | None]:
    """The words and the picture the i-th entry prints, from the row's own stated source.

    A row that says `entry.banner` stands on the wide sky; one that says `entry.picture`
    stands on the cover. A row that states neither takes the cover, else the banner.
    """
    if not scene.rows:
        return values_for(index), None
    entry = scene.rows[min(index, len(scene.rows) - 1)]
    if source == "entry.banner":
        return values_for(index), entry.banner or entry.picture
    if source == "entry.picture":
        return values_for(index), entry.picture or entry.banner
    return values_for(index), entry.picture or entry.banner


def _entry_of(scene: Scene, index: int):  # type: ignore[no-untyped-def]
    """The entry a part prints: the row's stated index, else the composition's first."""
    return scene.rows[min(index, len(scene.rows) - 1)] if scene.rows else None


def _token(scene: Scene):  # type: ignore[no-untyped-def]
    from .composition_facts import token_for

    return token_for(scene.style, scene.route)


def _region_parts(
    scene: Scene,
    region: StylePrimitive,
    x_px: int,
    y_px: int,
    w_px: int,
    h_px: int,
    cuts: Mapping[str, Cut],
    values_for: Callable[[int], Slots],
) -> list[tuple[Part, StylePrimitive]]:
    """One row's parts, measured in its box, each with the row that drew it."""
    results: list[tuple[Part, StylePrimitive]] = []
    frame_id = scene.frame.frame_id
    for child in _resolved(region, frame_id).children:
        values, picture = _scoped(scene, values_for, child.entry or 0, child.source)
        ctx = BlockContext(
            values=values,
            picture=picture,
            entry_count=len(scene.rows),
            frame_id=scene.frame.frame_id,
            type_scale=scene.frame.type_scale,
            entry_scope=lambda index, source=child.source: _scoped(
                scene, values_for, index, source
            ),
        )
        result: RenderResult = render_primitives(
            scene.style, [child], ctx, w_px, cuts, box=(x_px, y_px, w_px, h_px)
        )
        results.extend((part, part.source or child) for part in result.parts)
    return results


def _inner(
    box: tuple[int, int, int, int], region: StylePrimitive, frame_id: str = "a4"
) -> tuple[int, int]:
    """A region's block box x and width: its row inset by the row's own padding."""
    pads = pads_of(region, frame_id)
    if not pads:
        return box[0], box[2]
    if len(pads) != 4:
        raise FlowError("a region's pad_px states top, right, bottom, left")
    _top, right, _bottom, left = pads
    return box[0] + left, max(0, box[2] - left - right)


def pads_of(primitive: StylePrimitive, frame_id: str) -> tuple[int, int, int, int]:
    """The padding this frame uses, resolved once by the row's own contract."""
    return primitive.pads_for(frame_id)


def _passes(
    region: StylePrimitive, facts: Mapping[str, object] | None, findings: list[Reason]
) -> bool:
    """Whether the row's `requires` rules pass, in the one predicate language a route uses."""
    if not region.requires:
        return True
    if facts is None:
        return True
    for predicate in region.requires:
        value = facts.get(predicate.path)
        if not passes_predicate(predicate, value):
            findings.append(
                Reason(kind="limit", code="fit.region_empty", params={"region": str(region.id)})
            )
            return False
    return True


def _glue(region: StylePrimitive, frame_id: str) -> int:
    """The space a row states above itself, for this frame."""
    return glue_of(region, frame_id)


def glue_of(primitive: StylePrimitive, frame_id: str) -> int:
    """The space a row states above itself, for this frame."""
    glue = primitive.glue_for(frame_id)
    return glue.ideal_px if glue is not None else 0


def _clamp(px: int, height: RegionHeight) -> int:
    """A solved height, clamped by the row's own stated limits."""
    low = height.min_px if height.min_px is not None else 0
    high = height.max_px
    value = max(px, low)
    return min(value, high) if high is not None else value


__all__ = ["Row", "ShapeResult", "box_of", "measure_native", "render_shape", "solve"]
