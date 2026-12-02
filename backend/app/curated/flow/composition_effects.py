"""Compile a block's closed effects onto the plan primitives flow already knows.

No effect adds a page primitive or a CSS-only layer. Each one writes an existing
plan field (tone, src, role or a form mark) and stamps its code so the judge can
read what the composer did.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.block_language import EffectCode
from app.curated.contracts.block_language import Primitive as StylePrimitive
from app.curated.contracts.common import InkSource, Reason, chord_for, contrast_ratio
from app.curated.contracts.facts import Entry, Picture
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.form_marks import FormMarks
from app.curated.contracts.form_route import FormTokenValues
from app.curated.contracts.page_plan import Palette, Primitive, TextLine
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Frame, Style

from .blocks import Part
from .form_method import art_contrast, chord_of, house_night
from .plan import palette_for_look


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
        )
    fields: dict[str, object] = {}
    marks: dict[str, object] = {}
    effects: list[EffectCode] = []
    for effect in primitive.effects:
        effects.append(effect)
        if effect == "field.from_palette":
            # The ground keeps the tone its own role stated; the chord goes on its mark.
            if entry is not None:
                chord = (
                    chord_for(
                        token.fixed_colour,
                        contrast_floor=direction.palette.contrast_floor,
                        spread=direction.palette.spread,
                    )
                    if token is not None and token.fixed_colour is not None
                    else chord_of(entry, direction, night=house_night(style))
                )
                marks.update(night=chord.night, accent=chord.accent, ink=chord.ink)
                # The field says whose art it grounds: the judge traces the chord to that
                # show's own colour, and a reader of the plan knows the page's ground is art.
                fields["picture_item_id"] = entry.entry_id
        elif effect == "scrim":
            marks.update(
                scrim_px=int(primitive.scrim_px or direction.palette.scrim_px or 0),
                scrim_side=(
                    primitive.scrim_side
                    or (
                        "right"
                        if primitive.group == "sky:"
                        else direction.palette.scrim_side or "left"
                    )
                ),
                feather_px=int(direction.palette.feather_px or 0),
                scrim_core_px=int(primitive.scrim_core_px or 0),
            )
        elif effect == "numeral.clip":
            # The fill stays inside this show's own art; measured contrast against
            # the department's plane chooses its cover or its banner, and the same
            # measure decides whether the fill may be drawn at all.
            candidates = (
                (
                    (entry.picture, "entry.picture"),
                    (entry.banner, "entry.banner"),
                )
                if entry is not None
                else ()
            )
            usable = [
                (picture, path)
                for picture, path in candidates
                if picture is not None and picture.url and of(picture).affordance.refusal is None
            ]
            look = style.look_for_desk(desk_id)
            page = palette_for_look(style, look) if look is not None else None
            plane = page.stock if page is not None else None
            scored = [
                (art_contrast(picture, plane), picture, path)
                for picture, path in usable
                if plane is not None
            ] or [(0.0, picture, path) for picture, path in usable]
            winner = max(
                enumerate(scored),
                key=lambda item: (item[1][0], -item[0]),
                default=(0, (0.0, None, "")),
            )[1]
            ratio, picture, source = winner
            floor = direction.palette.contrast_floor
            focus = of(picture).capacity.focus if picture is not None else None
            # The numeral names the art it is cut from whether or not that art may fill it:
            # the page's own checks read the art of record, and a refused fill keeps it.
            fields.update(role="numeral", src=picture.url if picture is not None else None)
            # `cross` and `monumental` are the form's one decision and are stamped on the
            # page's first numeral by `compile_form_marks`; the effect only cuts the glyphs.
            marks.update(fill_fallback=direction.fill.fallback)
            if picture is not None and picture.url and ratio >= floor:
                # The art reads over the plane: fill the glyphs with it, and keep the
                # stated edge so an outline is legibility, never a spectacle.
                marks.update(fill_src=source, fill_focal=focus, fill_treatment="numeral_fill")
                marks["fill_reason"] = Reason(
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
                # Under the floor the fill would vanish into the plane (the `0` that
                # did). The glyphs then take the show's own colour that still clears
                # the plane, in the order the style's row states; the page's paper is
                # the last resort, so a cream numeral is a stated answer. The reader
                # draws the stated hex and the stated edge; the ratio rides the mark.
                ink, ink_source = _fallback_ink(
                    scored,
                    ink_order=direction.fill.fallback.ink,
                    page=page,
                    plane=plane,
                    floor=direction.fill.fallback.display_floor,
                )
                if ink is not None:
                    marks["fill_ink"] = ink
                fields.update(tone=direction.fill.fallback.tone)
                marks["fill_reason"] = Reason(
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
        elif effect == "bleed":
            # The geometry bleeds by the edges style data names. A field claims the
            # frame's width; a poster keeps its own pixels and only touches the edges.
            # The one bleed MARK is stamped later by the form compiler.
            edges = primitive.bleed_to
            # A full-bleed poster carries the mark the reader uses to drop
            # the picture's default hairline, on both halves of a diptych.
            marks["bleed"] = True
            if "top" in edges:
                fields["y_px"] = 0
            if "left" in edges:
                fields["x_px"] = 0
            if "width" in edges:
                fields["w_px"] = frame.width_px
            if "right" in edges:
                claimed = fields.get("w_px", plan.w_px)
                width = int(claimed) if isinstance(claimed, (int, float)) else plan.w_px
                fields["x_px"] = frame.width_px - width
    if plan.type == "picture" and primitive.picture_role == "ground":
        # The row states architecture, not a photograph: the reader fits the fit fact and
        # draws no frame around it (the marquee's hero sky, §15 rule 6).
        fields["role"] = "ground"
    if plan.type == "picture" and primitive.edge is not None:
        # A plate that meets its neighbour at a fold states the edges it hardens; a
        # picture that states none keeps the drawing it had (every edge hard).
        fields["edges"] = primitive.edge
    if effects:
        mark = plan.form or FormMarks(route_id=direction.route_id, form=direction.form)
        marks["effects"] = tuple(dict.fromkeys(effects))
        fields["form"] = mark.model_copy(update=marks)
    return plan.model_copy(update=fields)
