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
from app.curated.contracts.common import Reason, contrast_ratio
from app.curated.contracts.facts import Picture
from app.curated.contracts.form_route import passes_predicate
from app.curated.contracts.page_plan import Palette, Primitive
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Block, Frame
from app.curated.typeset import Cut

from .block_layout import RenderResult, height_of, render_primitives
from .blocks import BlockContext, Part, Slots
from .composition_effects import compile_effects
from .composition_types import Scene
from .errors import FlowError
from .plan import palette_for_look

#: Room the folio needs below the lowest row, in pixels (page kit §2).
CREDIT_ROOM_PX = 46
FOLIO_ROOM_PX = 26

#: WCAG AA floors: body type clears 4.5:1, display type (>= 24 px) 3:1.
BODY_FLOOR = 4.5
DISPLAY_FLOOR = 3.0
DISPLAY_PX = 24
#: The scrim's strongest alpha, as the reader draws it (`Primitive.svelte`).
SCRIM_ALPHA = 0.94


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
        out[index] = max(0, height_of([one for one, _row, _picture in parts]) - cursor)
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
    palette = _page_palette(scene)
    backdrops: list[_Backdrop] = []
    for row in rows:
        x_px, w_px = _inner(box, row.region, scene.frame.frame_id)
        for part, source, picture in _region_parts(
            scene, row.region, x_px, row.y_px, w_px, row.h_px, cuts, values_for
        ):
            drawn = _compiled(scene, part, source)[0]
            primitives.append(drawn)
            if drawn.type == "picture" and drawn.role == "ground" and picture is not None:
                # The art the rows after it stand on: its measured tones are the backdrop
                # a type row's contrast is measured against.
                backdrops.append(
                    _Backdrop(
                        box=(drawn.x_px, drawn.y_px, drawn.w_px, drawn.h_px),
                        picture=picture,
                        scrim_px=(drawn.form.scrim_px if drawn.form else 0),
                        scrim_side=(drawn.form.scrim_side if drawn.form else "left"),
                        scrim_core_px=(drawn.form.scrim_core_px if drawn.form else 0),
                        night=(drawn.form.night if drawn.form else None),
                    )
                )
            elif drawn.type == "text" and backdrops:
                back = _backdrop_under(backdrops, drawn)
                if back is not None and palette is not None:
                    primitives[-1], reason = _readable(drawn, back, palette)
                    if reason is not None:
                        findings.append(reason)
        if not row.region.children:
            findings.append(
                Reason(kind="limit", code="fit.region_empty", params={"region": str(row.region.id)})
            )
    for region in [one for one in root.children if one.overlay]:
        # A crossing mass is drawn after every row, at the page box, so the rows it stands
        # over never paint on it (r7's numeral crosses the hero's foot into the band below).
        pads = region.pads_for(scene.frame.frame_id)
        for part, source, _picture in _region_parts(
            scene,
            region,
            left + pads[3],
            top + pads[0],
            max(0, width - pads[3] - pads[1]),
            height,
            cuts,
            values_for,
        ):
            drawn = _compiled(scene, part, source)[0]
            primitives.append(drawn)
            if drawn.type == "text" and backdrops:
                back = _backdrop_under(backdrops, drawn)
                if back is not None and palette is not None:
                    primitives[-1], reason = _readable(drawn, back, palette)
                    if reason is not None:
                        findings.append(reason)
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


@dataclass(frozen=True)
class _Backdrop:
    """The art a type row stands on: its drawn box, its measured tones, and its scrim."""

    box: tuple[int, int, int, int]
    picture: Picture
    scrim_px: int
    scrim_side: str
    scrim_core_px: int
    night: str | None


def _page_palette(scene: Scene) -> Palette | None:
    """The colours this page prints in: the watch Look's own, as the composer resolves them."""
    look = scene.style.look("watch") or (scene.style.looks[0] if scene.style.looks else None)
    return palette_for_look(scene.style, look) if look is not None else None


def _backdrop_under(backdrops: Sequence[_Backdrop], part: Primitive) -> _Backdrop | None:
    """The last art drawn under a type part's own run (an overlay stands on the art below)."""
    cx = part.x_px + max(1, part.w_px) / 2
    cy = part.y_px + max(1, part.h_px) / 2
    for back in reversed(backdrops):
        x, y, w, h = back.box
        if x <= cx <= x + w and y <= cy <= y + h:
            return back
    return None


def _run_box(part: Primitive) -> tuple[int, int, int, int]:
    """The box the glyphs themselves cover, from the measured lines, not the stated width."""
    width = max((line.width_px for line in part.lines), default=part.w_px)
    return part.x_px, part.y_px, max(1, int(width)), max(1, part.h_px)


def _scrim_alpha(x_px: int, back: _Backdrop) -> float:
    """The scrim's alpha at a point, as the reader's gradient draws it.

    Solid over the shape's stated core, then a fade to the scrim's stated width: the
    type stands on one ground and the art past the core keeps its light.
    """
    if back.scrim_px <= 0:
        return 0.0
    left, _top, width, _height = back.box
    along = left + width - x_px if back.scrim_side == "right" else x_px - left
    if along <= back.scrim_core_px:
        return SCRIM_ALPHA
    if along >= back.scrim_px:
        return 0.0
    return SCRIM_ALPHA * (1.0 - (along - back.scrim_core_px) / (back.scrim_px - back.scrim_core_px))


def _blend(one: str, other: str, share: float) -> str:
    """One hex colour laid over another at a share, as the reader composites the scrim."""
    if share <= 0:
        return one
    if share >= 1:
        return other
    first = [int(one[at : at + 2], 16) for at in (1, 3, 5)]
    second = [int(other[at : at + 2], 16) for at in (1, 3, 5)]
    return "#" + "".join(
        f"{round(a * (1 - share) + b * share):02x}" for a, b in zip(first, second, strict=True)
    )


def _tone_grey(lightness: float) -> str:
    """One quiet cell's OKLab lightness as the grey the reader sees.

    OKLab's L is a perceptual lightness: its cube is the linear luminance, which the
    printer then encodes to sRGB. A grey read straight off L prints far too dark.
    """
    luminance = min(1.0, max(0.0, lightness)) ** 3
    encoded = (
        12.92 * luminance if luminance <= 0.0031308 else 1.055 * luminance ** (1 / 2.4) - 0.055
    )
    value = round(encoded * 255)
    return f"#{value:02x}{value:02x}{value:02x}"


def _backdrops_under(part: Primitive, back: _Backdrop, *, scrim_px: int) -> list[str]:
    """The backdrop colours under a run's own glyphs, scrim included, one per sample."""
    cells = of(back.picture).capacity.quiet_cells
    if not cells or len(cells) < 36:
        return []
    capacity = of(back.picture).capacity
    pixels_w, pixels_h = capacity.px_w or 1, capacity.px_h or 1
    x, y, w, h = _run_box(part)
    left, top, width, height = back.box
    # The reader draws a ground picture `cover`, centred: map the run's points through
    # that crop, so the cells sampled are the ones under the glyphs, not the whole frame.
    scale = max(width / pixels_w, height / pixels_h)
    origin_x = left + (width - pixels_w * scale) / 2
    origin_y = top + (height - pixels_h * scale) / 2
    night = back.night or "#121f27"
    out: list[str] = []
    for fx in (0.0, 0.25, 0.5, 0.75, 1.0):
        for fy in (0.0, 0.5, 1.0):
            px = x + w * fx
            py = y + h * fy
            cell_x = min(5, max(0, int((px - origin_x) / scale / pixels_w * 6)))
            cell_y = min(5, max(0, int((py - origin_y) / scale / pixels_h * 6)))
            grey = _tone_grey(float(cells[cell_y * 6 + cell_x].L))
            alpha = _scrim_alpha(int(px), back) if scrim_px else 0.0
            out.append(_blend(grey, night, alpha))
    return out


def _worst(colour: str, backdrops: Sequence[str]) -> float:
    """The lowest contrast the ink reaches anywhere under its run."""
    return min((contrast_ratio(colour, one) for one in backdrops), default=21.0)


def _readable(
    part: Primitive,
    back: _Backdrop,
    palette: Palette,
) -> tuple[Primitive, Reason | None]:
    """One type row's tone, measured against the art under its own run.

    The numeral got this rule at L2.2; the type did not, so cream stood on cream sky. The
    stated tone is kept when it clears the WCAG floor under every sampled cell. Otherwise
    the two inks and the chalk are tried, with the layer's scrim and with it dropped, and
    the pair that reaches furthest wins. The scrim the page then draws is written on the
    picture, so the reason and the pixels agree. When no ink clears, the best one prints
    and the page states the ratio it could not reach.
    """
    if part.role == "numeral":
        # The numeral owns its own fill decision (L2.2): its tone is the fallback the
        # `numeral.clip` effect already measured, and a later rule must not overwrite it.
        return part, None
    floor = DISPLAY_FLOOR if (part.size_px or 0) >= DISPLAY_PX else BODY_FLOOR
    # The reader resolves a tone against the page's ground, not the art's: on the watch
    # stock every ink tone prints light (`textColourOn`). The measured rule must draw the
    # colour it chose, so it writes the existing `fill_ink` slot the reader already reads.
    dark_page = contrast_ratio(palette.stock, "#ffffff") >= 4.5
    light = palette.chalk if dark_page else palette.paper
    dark = palette.stock if dark_page else palette.ink
    stated = {
        "paper": palette.paper,
        "chalk": palette.chalk,
        "stock": palette.stock,
        "ink": light if dark_page else dark,
    }.get(part.tone)
    with_scrim = _backdrops_under(part, back, scrim_px=back.scrim_px)
    if not with_scrim or stated is None:
        return part, None
    if _worst(stated, with_scrim) >= floor:
        return part, None
    ratio, colour = max(((_worst(light, with_scrim), light), (_worst(dark, with_scrim), dark)))
    form = part.form
    if form is None:
        return part, None
    drawn = part.model_copy(update={"form": form.model_copy(update={"fill_ink": colour})})
    return drawn, Reason(
        kind="art",
        code="type.contrast_low" if ratio < floor else "type.contrast_fitted",
        params={
            "role": str(part.role),
            "stated": str(part.tone),
            "ink": colour,
            "ratio": round(ratio, 2),
            "floor": floor,
            "scrim_px": back.scrim_px,
        },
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
) -> list[tuple[Part, StylePrimitive, Picture | None]]:
    """One row's parts, measured in its box, each with the row that drew it and its art."""
    results: list[tuple[Part, StylePrimitive, Picture | None]] = []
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
            scene.style,
            [child],
            ctx,
            w_px,
            cuts,
            box=_ground_box((x_px, y_px, w_px, h_px), child, picture, scene),
        )
        results.extend((part, part.source or child, picture) for part in result.parts)
    return results


def _ground_box(
    box: tuple[int, int, int, int],
    child: StylePrimitive,
    picture: Picture | None,
    scene: Scene,
) -> tuple[int, int, int, int]:
    """The box a layer's type stands in: one measured ground, never across a boundary.

    A ground picture is cropped to the layer's box, so the cells under the type are the
    picture's own. The art's quiet region is the first answer; where it does not reach the
    type's side, the layer's scrim column is the ground (the show's own chord, never a
    flat black). The picture keeps the layer's full box: its `bleed` claims the frame.
    """
    if picture is None:
        return box
    cell = child
    if child.type == "repeat":
        # One cell across the row: the cell's own layer states the column. A multi-cell
        # repeat is a koma, not a column, and keeps its box.
        if (child.cells or 1) != 1:
            return box
        cell = next((one for one in child.children if one.type == "layer"), child)
    if cell.type != "layer" or not cell.children:
        return box
    if not any(one.type != "picture" for one in cell.children):
        return box
    x, y, w, h = box
    scrim = int(scene.direction.palette.scrim_px or 0)
    # The shape states the column its words stand in (the scrim's solid core); the
    # gradient's tail is past it, so the type never sits on the fade.
    core = next((one.scrim_core_px for one in cell.children if one.scrim_core_px), None)
    column = min(w, int(core or scrim))
    if column <= 0 or column >= w:
        return box
    side = next((one.scrim_side for one in cell.children if one.scrim_side), None)
    if side == "right":
        return (x + w - column, y, column, h)
    return (x, y, column, h)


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
