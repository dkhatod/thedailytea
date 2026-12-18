"""Compile a block's effects onto the plan primitives flow already knows.

An effect is a **recipe** the style ships (`styles/<name>/effects.json`, ADR-0122 item 7): an
ordered list of the measured stamps this module owns — `chord`, `scrim`, `numeral_fill`,
`bleed` — plus constant field writes. No effect adds a page primitive or a CSS-only layer; each
stamp writes an existing plan field (tone, src, role or a form mark) and the recipe's id is
stamped so the judge can read what the composer did.

The ripple is the whole extensibility claim: a block names an effect, the style states which
steps that effect runs, and a block that names an effect the style does not ship is refused at
load (`effect.recipe_unknown`), never drawn as nothing.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from app.curated.contracts.block_language import Primitive as StylePrimitive
from app.curated.contracts.common import InkSource, Reason, chord_for, contrast_ratio
from app.curated.contracts.effect_recipe import SetStep, StampStep
from app.curated.contracts.facts import Entry, Picture
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.form_marks import FormMarks
from app.curated.contracts.form_route import FormTokenValues
from app.curated.contracts.page_plan import Palette, Primitive, TextLine
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Frame, Style

from .blocks import Part
from .draw import filter_of, transform_of
from .errors import FlowError
from .form_method import art_contrast, chord_of, house_night
from .plan_assemble import palette_for_look


def _fallback_ink(
    scored: Sequence[tuple[float, Picture | None, str]],
    *,
    ink_order: tuple[InkSource, ...],
    page: Palette | None,
    plane: str | None,
    floor: float,
) -> tuple[str | None, str]:
    """The show's own colour that clears the plane, else the page's paper.

    `scored` is the show's printable art in measured-contrast order, so the first
    colour is the art the numeral would have been cut from. `accent` and `ink` are the
    palette values ingest already measured; `paper` is the page's own colour, from the
    same palette the plane came from. Nothing is invented: a colour no source measured
    is never printed, and the caller then keeps the stated tone.
    """
    for _ratio, picture, source in scored:
        palette = of(picture).palette if picture is not None else None
        if palette is None or plane is None:
            continue
        for name in ink_order:
            colour = {
                # The show's own colour prints as measured: a numeral is display type, so
                # its floor is the large-text one, and the true hue beats a corrected hue.
                "accent": (
                    palette.accent if contrast_ratio(palette.accent, plane) >= floor else None
                ),
                # Under that floor the same hue is lifted only as far as it has to be:
                # the capability the lead's own chord already uses.
                "light": chord_for(palette.accent, contrast_floor=floor).accent,
                "ink": palette.ink,
            }.get(name)
            if colour is not None and contrast_ratio(colour, plane) >= floor:
                return colour, f"{source.partition('.')[2]}.{name}"
    if (
        "paper" in ink_order
        and page is not None
        and plane is not None
        and contrast_ratio(page.paper, plane) >= floor
    ):
        return page.paper, "paper"
    return None, "none"


@dataclass
class _Writes:
    """What the recipes of one drawn part wrote: the plan's fields and its form marks."""

    fields: dict[str, object] = field(default_factory=dict)
    marks: dict[str, object] = field(default_factory=dict)
    effects: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class _Context:
    """Everything a stamp may read: the part, the style, the form's own direction, the facts."""

    plan: Primitive
    primitive: StylePrimitive
    style: Style
    direction: FormDirection
    frame: Frame
    entry: Entry | None
    token: FormTokenValues | None
    desk_id: str


def _stamp_chord(writes: _Writes, ctx: _Context) -> None:
    """`field.from_palette`: the show's measured night, accent and ink, as form marks."""
    if ctx.entry is None:
        return
    token = ctx.token
    direction = ctx.direction
    chord = (
        chord_for(
            token.fixed_colour,
            contrast_floor=direction.palette.contrast_floor,
            spread=direction.palette.spread,
        )
        if token is not None and token.fixed_colour is not None
        else chord_of(ctx.entry, direction, night=house_night(ctx.style))
    )
    writes.marks.update(night=chord.night, accent=chord.accent, ink=chord.ink)
    # The field says whose art it grounds: the judge traces the chord to that show's own
    # colour, and a reader of the plan knows the page's ground is art (NX3).
    writes.fields["picture_item_id"] = ctx.entry.entry_id


def _stamp_scrim(writes: _Writes, ctx: _Context) -> None:
    """`scrim`: the ground's feather and the type's one solid band, from the style's rows."""
    primitive = ctx.primitive
    writes.marks.update(
        scrim_px=int(primitive.scrim_px or ctx.direction.palette.scrim_px or 0),
        scrim_side=(
            primitive.scrim_side
            or (
                "right" if primitive.group == "sky:" else ctx.direction.palette.scrim_side or "left"
            )
        ),
        feather_px=int(
            primitive.feather_px
            if primitive.feather_px is not None
            else (ctx.direction.palette.feather_px or 0)
        ),
        scrim_core_px=int(primitive.scrim_core_px or 0),
    )


def _stamp_numeral_fill(writes: _Writes, ctx: _Context) -> None:
    """`numeral.clip`: the numeral's art fill, measured against the department's plane.

    The fill stays inside this show's own art; measured contrast against the plane chooses its
    cover or its banner, and the same measure decides whether the fill may be drawn at all.
    """
    style, direction, entry = ctx.style, ctx.direction, ctx.entry
    candidates = (
        ((entry.picture, "entry.picture"), (entry.banner, "entry.banner"))
        if entry is not None
        else ()
    )
    usable = [
        (picture, path)
        for picture, path in candidates
        if picture is not None and picture.url and of(picture).affordance.refusal is None
    ]
    look = style.look_for_desk(ctx.desk_id)
    page = palette_for_look(style, look) if look is not None else None
    plane = page.stock if page is not None else None
    scored = [
        (art_contrast(picture, plane), picture, path)
        for picture, path in usable
        if plane is not None
    ] or [(0.0, picture, path) for picture, path in usable]
    ratio, picture, source = max(
        enumerate(scored),
        key=lambda item: (item[1][0], -item[0]),
        default=(0, (0.0, None, "")),
    )[1]
    floor = direction.palette.contrast_floor
    focus = of(picture).capacity.focus if picture is not None else None
    # The numeral names the art it is cut from whether or not that art may fill it: the page's
    # own checks read the art of record, and a refused fill keeps it.
    writes.fields.update(role="numeral", src=picture.url if picture is not None else None)
    # `cross` and `monumental` are the form's one decision and are stamped on the page's first
    # numeral by `compile_form_marks`; the effect only cuts the glyphs.
    writes.marks.update(fill_fallback=direction.fill.fallback)
    if picture is not None and picture.url and ratio >= floor:
        # The art reads over the plane: fill the glyphs with it, and keep the stated edge so an
        # outline is legibility, never a spectacle.
        writes.marks.update(fill_src=source, fill_focal=focus, fill_treatment="numeral_fill")
        writes.marks["fill_reason"] = Reason(
            kind="art",
            code="numeral.art_contrast",
            params={
                "source": source,
                "ratio": round(ratio, 2),
                "other": round(
                    max((score for score, _, _ in scored if score < ratio), default=0.0), 2
                ),
            },
        )
    elif picture is not None and picture.url:
        # Under the floor the fill would vanish into the plane (the `0` that did). The glyphs
        # then take the show's own colour that still clears the plane, in the order the style's
        # row states; the page's paper is the last resort, so a cream numeral is a stated
        # answer. The reader draws the stated hex and the stated edge; the ratio rides the mark.
        ink, ink_source = _fallback_ink(
            scored,
            ink_order=direction.fill.fallback.ink,
            page=page,
            plane=plane,
            floor=direction.fill.fallback.display_floor,
        )
        if ink is not None:
            writes.marks["fill_ink"] = ink
        writes.fields.update(tone=direction.fill.fallback.tone)
        writes.marks["fill_reason"] = Reason(
            kind="art",
            code="numeral.contrast_low",
            params={
                "ratio": round(ratio, 2),
                "floor": floor,
                "item": entry.entry_id if entry is not None else "none",
                "ink": ink or "none",
                "ink_source": ink_source,
            },
        )


def _stamp_bleed(writes: _Writes, ctx: _Context) -> None:
    """`bleed`: the geometry claims the edges the style names; the mark drops the hairline."""
    primitive, frame, plan = ctx.primitive, ctx.frame, ctx.plan
    edges = primitive.bleed_to
    # A full-bleed poster carries the mark the reader uses to drop the picture's default
    # hairline, on both halves of a diptych.
    writes.marks["bleed"] = True
    if "top" in edges:
        writes.fields["y_px"] = 0
    if "left" in edges:
        writes.fields["x_px"] = 0
    if "width" in edges:
        writes.fields["w_px"] = frame.width_px
    if "right" in edges:
        claimed = writes.fields.get("w_px", plan.w_px)
        width = int(claimed) if isinstance(claimed, (int, float)) else plan.w_px
        writes.fields["x_px"] = frame.width_px - width


#: The closed set of measured stamps, by the name a recipe states.
_STAMPS = {
    "chord": _stamp_chord,
    "scrim": _stamp_scrim,
    "numeral_fill": _stamp_numeral_fill,
    "bleed": _stamp_bleed,
}


def _set_constant(step: SetStep, writes: _Writes) -> None:
    """One constant write, type-checked against the plan field it sets."""
    value = step.value
    field_name = step.set_field
    if field_name in ("z",) and not isinstance(value, int):
        raise FlowError(f"a recipe sets {field_name} to a whole number, not {value!r}")
    if field_name == "opacity" and not isinstance(value, (int, float)):
        raise FlowError(f"a recipe sets opacity to a number, not {value!r}")
    if field_name == "stroke_only" and not isinstance(value, bool):
        raise FlowError(f"a recipe sets stroke_only to true or false, not {value!r}")
    writes.fields[field_name] = value


def _drawing_fields(
    primitive: StylePrimitive,
    part: Part | Primitive,
    plan: Primitive,
    style: Style,
    desk_id: str,
    writes: _Writes,
) -> None:
    """The row's own drawing rows on the plan, before any recipe adjusts them.

    A recipe composes **on top of** the row: the row states what the part is (its marks, its
    clip, its transform, its stated print properties), and an effect may then change one of
    them (a numeral recipe sets the role, a look sets a tone). Nothing here is invented: a field
    the row does not state is not written.
    """
    drawn = part.drawn if isinstance(part, Part) else None
    if drawn is not None:
        if drawn.shape:
            writes.fields["shape"] = drawn.shape
        if drawn.clip is not None:
            writes.fields["clip"] = drawn.clip
    if primitive.picture_focal is not None:
        writes.fields["picture_focal"] = primitive.picture_focal
    turned = transform_of(primitive.transform, plan.x_px, plan.y_px, plan.w_px, plan.h_px)
    if turned is not None:
        writes.fields["transform"] = turned
    if primitive.opacity is not None:
        writes.fields["opacity"] = primitive.opacity
    if primitive.blend is not None:
        writes.fields["blend"] = primitive.blend
    if primitive.z is not None:
        writes.fields["z"] = primitive.z
    if primitive.stroke_only:
        writes.fields["stroke_only"] = True
        writes.fields["stroke_px"] = primitive.stroke_px
        writes.fields["stroke_tone"] = primitive.stroke_tone
    if primitive.writing_mode != "horizontal":
        writes.fields["writing_mode"] = primitive.writing_mode
    look = style.look_for_desk(desk_id)
    palette = palette_for_look(style, look) if look is not None else None
    treatment = filter_of(primitive, palette)
    if treatment is not None:
        writes.fields["filter"] = treatment


def compile_effects(
    primitive: StylePrimitive,
    part: Part | Primitive,
    *,
    style: Style,
    direction: FormDirection,
    frame: Frame,
    entry: Entry | None = None,
    token: FormTokenValues | None = None,
    desk_id: str = "",
) -> Primitive:
    """One measured part or drawn picture becomes a plan primitive with its effects."""
    if isinstance(part, Primitive):
        plan = part.model_copy(
            update={
                "group_id": part.group_id or primitive.group,
                "form": FormMarks(route_id=direction.route_id, form=direction.form),
            }
        )
    else:
        plan = Primitive(
            type=part.type,  # type: ignore[arg-type]
            x_px=max(0, part.x_px),
            y_px=max(0, part.y_px),
            w_px=max(1, part.w_px),
            h_px=max(1, part.height_px),
            role=part.role,  # type: ignore[arg-type]
            kind=primitive.style if primitive.style in style.body_blocks else None,
            cut=part.cut or None,
            size_px=part.size_px or None,
            line_px=part.line_px or None,
            caps=part.caps,
            tracking_px=part.tracking_px,
            initial_lines=part.initial_lines,
            lines=[TextLine(text=line.text, width_px=line.width_px) for line in part.lines],
            alt=part.alt,
            src=part.src,
            badge=part.badge,
            picture_item_id=part.picture_item_id,
            picture_scale=part.picture_scale,
            anchor=part.anchor,
            tone=part.tone,
            align=part.align,
            group_id=part.group_id or primitive.group,
            form=FormMarks(route_id=direction.route_id, form=direction.form),
            # A shape part's marks are built with it: the plan refuses a shape with none, so the
            # measured geometry must arrive before the drawing pass adds anything else.
            shape=part.drawn.shape if part.drawn is not None else (),
            clip=part.drawn.clip if part.drawn is not None else None,
        )
    writes = _Writes()
    _drawing_fields(primitive, part, plan, style, desk_id, writes)
    if writes.fields:
        # The recipes read the plan the reader would draw: the row's own box and marks first.
        plan = plan.model_copy(update=writes.fields)
    context = _Context(
        plan=plan,
        primitive=primitive,
        style=style,
        direction=direction,
        frame=frame,
        entry=entry,
        token=token,
        desk_id=desk_id,
    )
    for effect in primitive.effects:
        recipe = style.effect_recipes.get(effect)
        if recipe is None:
            # A style that names an effect it does not ship cannot be drawn as asked. The load
            # refuses it (`effect.recipe_unknown`); a caller that built the row by hand gets the
            # same answer here rather than a page missing its look.
            raise FlowError(f"effect {effect!r} is not a recipe this style ships")
        writes.effects.append(effect)
        for step in recipe.steps:
            if isinstance(step, StampStep):
                _STAMPS[step.stamp](writes, context)
            else:
                _set_constant(step, writes)
    if plan.type == "picture" and primitive.picture_role == "ground":
        # The row states architecture, not a photograph: the reader fits the fit fact and
        # draws no frame around it (the marquee's hero sky, §15 rule 6).
        writes.fields["role"] = "ground"
    if plan.type == "picture" and primitive.edge is not None:
        # A plate that meets its neighbour at a fold states the edges it hardens; a picture that
        # states none keeps the drawing it had (every edge hard).
        writes.fields["edges"] = primitive.edge
    if writes.effects:
        mark = plan.form or FormMarks(route_id=direction.route_id, form=direction.form)
        writes.marks["effects"] = tuple(dict.fromkeys(writes.effects))
        writes.fields["form"] = mark.model_copy(update=writes.marks)
    return plan.model_copy(update=writes.fields)
