"""Compile a block's closed effects onto the plan primitives flow already knows.

No effect adds a page primitive or a CSS-only layer. Each one writes an existing
plan field (tone, src, role or a form mark) and stamps its code so the judge can
read what the composer did.
"""

from __future__ import annotations

from app.curated.contracts.block_language import EffectCode
from app.curated.contracts.block_language import Primitive as StylePrimitive
from app.curated.contracts.common import Reason, chord_for
from app.curated.contracts.facts import Entry
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.form_marks import FormMarks
from app.curated.contracts.form_route import FormTokenValues
from app.curated.contracts.page_plan import Primitive, TextLine
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Frame, Style

from .blocks import Part
from .form_method import art_contrast, chord_of
from .plan import palette_for_look


def compile_effects(
    primitive: StylePrimitive,
    part: Part | Primitive,
    *,
    style: Style,
    direction: FormDirection,
    frame: Frame,
    entry: Entry | None = None,
    token: FormTokenValues | None = None,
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
                    else chord_of(entry, direction)
                )
                marks.update(night=chord.night, accent=chord.accent, ink=chord.ink)
        elif effect == "scrim":
            marks.update(
                scrim_px=int(direction.palette.scrim_px or 0),
                scrim_side=(
                    "right" if primitive.group == "sky:" else direction.palette.scrim_side or "left"
                ),
                feather_px=int(direction.palette.feather_px or 0),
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
            look = style.look("watch") or (style.looks[0] if style.looks else None)
            plane = palette_for_look(style, look).stock if look is not None else None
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
            fields.update(role="numeral")
            marks.update(
                cross=True,
                monumental=True,
                fill_fallback=direction.fill.fallback,
            )
            if picture is not None and picture.url and ratio >= floor:
                # The art reads over the plane: fill the glyphs with it, and keep the
                # stated edge so an outline is legibility, never a spectacle.
                fields.update(src=picture.url)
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
                # did): print the stated fallback ink, state the measured ratio where
                # the fill decision lives, and let the reader draw the stated edge.
                fields.update(tone=direction.fill.fallback.tone)
                marks["fill_reason"] = Reason(
                    kind="art",
                    code="numeral.contrast_low",
                    params={
                        "ratio": round(ratio, 2),
                        "floor": floor,
                        "item": entry.entry_id if entry is not None else "none",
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
    if plan.type == "picture" and primitive.edge is not None:
        # A plate that meets its neighbour at a fold states the edges it hardens; a
        # picture that states none keeps the drawing it had (every edge hard).
        fields["edges"] = primitive.edge
    if effects:
        mark = plan.form or FormMarks(route_id=direction.route_id, form=direction.form)
        marks["effects"] = tuple(dict.fromkeys(effects))
        fields["form"] = mark.model_copy(update=marks)
    return plan.model_copy(update=fields)
