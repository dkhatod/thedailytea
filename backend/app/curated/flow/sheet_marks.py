# ruff: noqa: S311
"""Quiet cut-paper sheet procedure for schema16 procedural sections.

One sheet page per frame, fit-or-refuse. Every designer value comes from the style's
closed presentation rows and pack tokens; every primitive is one the reader already draws.
No section id, kind or subject word branches here: the installed quiet packs share
the same procedures and differ by data alone.
"""

from __future__ import annotations

import hashlib
import math
import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from app.curated.contracts.common import Reason, Tone
from app.curated.contracts.page_draw import Clip, Filter, ShapeGeometry, Transform
from app.curated.contracts.page_plan import (
    Primitive,
)
from app.curated.contracts.picture_facts import of
from app.curated.contracts.picture_scale import stated
from app.curated.contracts.presentation import (
    Presentation,
    SectionPresentation,
    SheetBox,
    SheetFrame,
    SheetRecipe,
)
from app.curated.contracts.procedural_section import (
    SectionContract,
    SectionInput,
    SectionOffer,
    reason,
)
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .section_palette import PaletteResult
from .section_text import Box, _primitive_role, measure_text

Point = tuple[float, float]


class _Refuse(Exception):
    def __init__(self, reasons: Sequence[Reason]):
        super().__init__("sheet refused")
        self.reasons = tuple(reasons)


def _parse_instant(raw: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed


def _seed_float(section_id: str, seed: int, slot: str, span: float) -> float:
    if span <= 0:
        return 0.0
    digest = hashlib.sha256(f"{section_id}|{seed}|{slot}".encode()).digest()
    unit = int.from_bytes(digest[:8], "big") / (2**64 - 1)
    return (unit * 2 - 1) * span


def _seed_rng(section_id: str, seed: int, slot: str, index: int) -> random.Random:
    digest = hashlib.sha256(f"{section_id}|{seed}|{slot}|{index}".encode()).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def _torn_points(
    section_id: str, seed: int, slot: str, index: int, width: int, height: int, target: int
) -> tuple[Point, ...]:
    rng = _seed_rng(section_id, seed, slot, index)
    per_edge = max(8, (target + 3) // 4)
    jitter = max(1.0, min(width, height) * 0.012)
    points: list[Point] = []
    edges = (
        ((0.0, 0.0), (float(width), 0.0)),
        ((float(width), 0.0), (float(width), float(height))),
        ((float(width), float(height)), (0.0, float(height))),
        ((0.0, float(height)), (0.0, 0.0)),
    )
    for (ax, ay), (bx, by) in edges:
        length = math.hypot(bx - ax, by - ay) or 1.0
        nx, ny = -(by - ay) / length, (bx - ax) / length
        for step in range(per_edge):
            t = step / per_edge
            x = ax + (bx - ax) * t + nx * rng.uniform(-jitter, jitter)
            y = ay + (by - ay) * t + ny * rng.uniform(-jitter, jitter)
            points.append((max(0.0, min(float(width), x)), max(0.0, min(float(height), y))))
    return tuple(points)


def _transform(x: int, y: int, w: int, h: int, deg: float) -> Transform:
    rad = math.radians(abs(deg))
    bw = w * math.cos(rad) + h * math.sin(rad)
    bh = w * math.sin(rad) + h * math.cos(rad)
    x0 = min(x, math.floor(x - (bw - w) / 2)) - 1
    y0 = min(y, math.floor(y - (bh - h) / 2)) - 1
    x1 = max(x + w, math.ceil(x + w + (bw - w) / 2)) + 1
    y1 = max(y + h, math.ceil(y + h + (bh - h) / 2)) + 1
    return Transform(
        rotate_deg=deg,
        bounds_px=(x0, y0, max(1, x1 - x0), max(1, y1 - y0)),
    )


def _polygon(w: int, h: int) -> tuple[Point, ...]:
    return ((0.0, 0.0), (float(w), 0.0), (float(w), float(h)), (0.0, float(h)))


@dataclass
class SheetBuilderBase:
    style: Style
    frame: Frame
    contract: SectionContract
    input_: SectionInput
    offer: SectionOffer
    selected: SectionPresentation
    presentation: Presentation
    sheet: SheetRecipe
    preset: SheetFrame
    palette: PaletteResult
    cuts: Mapping[str, Cut]
    reasons: list[Reason]
    primitives: list[Primitive]
    z_order: tuple[str, ...]

    @property
    def roles(self):
        return self.selected.roles

    def _slot(self, name: str) -> SheetBox:
        box = self.preset.slots.get(name)
        if box is None:
            raise _Refuse(
                [reason("sheet.frame_missing", "layout", slot=name, frame=self.frame.frame_id)]
            )
        return box

    def _z(self, slot: str, offset: int = 0) -> int:
        rank = self.z_order.index(slot) if slot in self.z_order else len(self.z_order)
        return (rank + 1) * 10 + offset

    def _add(self, primitive: Primitive) -> Primitive:
        self.primitives.append(primitive)
        return primitive

    def _text(
        self,
        role_name: str,
        text: str,
        *,
        x: int,
        y: int,
        width: int,
        slot: str,
        group: str,
        tone: Tone | None = None,
        align: str = "left",
        tail: str | None = None,
        tail_w: int = 0,
        findings: list[Reason] | None = None,
    ) -> tuple[Primitive, Box]:
        if tail:
            usable = max(1, width - tail_w)
            measured = measure_text(
                self.style, self.frame, role_name, text, usable, self.cuts, findings
            )
        else:
            measured = measure_text(
                self.style, self.frame, role_name, text, width, self.cuts, findings
            )
        if measured is None:
            raise _Refuse([reason("facts_missing", "layout", source=self.offer.id, field="text")])
        lines, height, line_px, cut_id = measured
        if tail:
            lines = [
                lines[0].model_copy(update={"tail": tail, "tail_w_px": tail_w}),
                *lines[1:],
            ]
        base = self.style.types.get(role_name)
        if base is None:
            raise _Refuse(
                [
                    reason(
                        "presentation_recipe_unsupported",
                        "layout",
                        feature="type_role",
                        recipe=role_name,
                    )
                ]
            )
        spec = self.frame.type_scale.spec(role_name, base)
        primitive = Primitive(
            type="text",
            role=_primitive_role(role_name),
            tone=tone or "ink",
            cut=cut_id,
            size_px=spec.size_px,
            line_px=line_px,
            caps=spec.caps,
            tracking_px=spec.tracking_px,
            x_px=x,
            y_px=y,
            w_px=int(width),
            h_px=int(height),
            lines=lines,
            item_id=self.offer.id,
            group_id=f"sheet:{group}",
            z=self._z(slot, 20),
            align="right" if align == "right" else "left",
        )
        self._add(primitive)
        return primitive, (x, y, width, height)

    def _shape(
        self,
        slot: str,
        x: int,
        y: int,
        w: int,
        h: int,
        *,
        group: str,
        tone: Tone,
        shape: Sequence[ShapeGeometry],
        z: int,
        opacity: float | None = None,
        blend: Literal["multiply", "normal"] | None = None,
        filter_: Filter | None = None,
        transform: Transform | None = None,
    ) -> Primitive:
        primitive = Primitive(
            type="shape",
            role="ground" if slot in ("surface", "colophon") else "rule",
            tone=tone,
            x_px=x,
            y_px=y,
            w_px=max(1, w),
            h_px=max(1, h),
            shape=tuple(shape),
            item_id=self.offer.id,
            group_id=f"sheet:{group}",
            z=z,
            opacity=opacity,
            blend=blend,
            filter=filter_,
            transform=transform,
        )
        self._add(primitive)
        return primitive

    def _rect_shape(
        self,
        slot: str,
        x: int,
        y: int,
        w: int,
        h: int,
        *,
        group: str,
        tone: Tone,
        z: int,
        points: Sequence[Point] | None = None,
        opacity: float | None = None,
        blend: Literal["multiply", "normal"] | None = None,
        filter_: Filter | None = None,
        transform: Transform | None = None,
    ) -> Primitive:
        geom = ShapeGeometry(kind="polygon", points=tuple(points or _polygon(w, h)), fill=tone)
        return self._shape(
            slot,
            x,
            y,
            w,
            h,
            group=group,
            tone=tone,
            shape=(geom,),
            z=z,
            opacity=opacity,
            blend=blend,
            filter_=filter_,
            transform=transform,
        )

    def _fit(self, slot: str, used: int, room: int, cause: str = "slot_overflow") -> None:
        if used > room:
            raise _Refuse(
                [
                    reason(
                        "sheet_fit",
                        "layout",
                        cause=cause,
                        slot=slot,
                        needed_px=int(used),
                        room_px=int(room),
                    )
                ]
            )

    def surface(self) -> None:
        recipe = self.presentation.recipes.surface[self.selected.surface]
        width, height = self.frame.width_px, self.frame.height_px
        ink = self.palette.palette.ink
        for index, (pitch, alpha, opacity, tone) in enumerate(
            (
                (recipe.grain_pitch_px, recipe.grain_alpha, recipe.grain_opacity, "paper"),
                (recipe.fiber_pitch_px, recipe.fiber_alpha, recipe.fiber_opacity, "stock"),
            )
        ):
            self._rect_shape(
                "surface",
                0,
                0,
                width,
                height,
                group=f"surface:{'grain' if index == 0 else 'fiber'}",
                tone=tone,
                z=index,
                opacity=opacity,
                blend="multiply",
                filter_=Filter(
                    kind="noise", ink_hex=ink, pitch_px=float(pitch), alpha=float(alpha)
                ),
            )
        self.reasons.append(
            reason(
                "surface_treatment",
                "layout",
                recipe=self.selected.surface,
                grain_pitch_px=recipe.grain_pitch_px,
                fiber_pitch_px=recipe.fiber_pitch_px,
            )
        )

    def plate(self) -> None:
        recipe = self.presentation.recipes.plate[self.selected.plate]
        picture = self.offer.picture
        if picture is None or not (picture.url or "").strip():
            raise _Refuse([reason("image_missing", "material", source=self.offer.id)])
        facts = of(picture)
        refusal = facts.affordance.refusal
        native_w = int(facts.capacity.px_w or 0)
        native_h = int(facts.capacity.px_h or 0)
        if refusal is not None or not native_w or not native_h:
            raise _Refuse(
                [
                    reason(
                        "image_unavailable",
                        "material",
                        source=self.offer.id,
                        cause=str(refusal) if refusal is not None else "unmeasured",
                    )
                ]
            )
        box = self._slot("plate")
        scale_factor = min(box.w_px / native_w, box.h_px / native_h, 1.0)
        drawn_w = max(1, round(native_w * scale_factor))
        drawn_h = max(1, round(native_h * scale_factor))
        x = box.x_px + (box.w_px - drawn_w) // 2
        y = box.y_px + (box.h_px - drawn_h) // 2
        swing = (
            _seed_float(self.input_.id, self.input_.seed, "plate", recipe.seed_swing_deg)
            if "plate" in self.selected.seed_slots
            else 0.0
        )
        angle = recipe.rotation_deg + swing
        if abs(angle) < 0.05:
            angle = 0.05 if angle >= 0 else -0.05
        base_z = self._z("plate")
        ink = self.palette.palette.ink
        shadow_w = box.w_px + 10
        shadow_h = box.h_px + 10
        self._rect_shape(
            "plate",
            x + 8,
            y + 10,
            shadow_w,
            shadow_h,
            group="plate:shadow",
            tone="ink",
            z=base_z - 3,
            opacity=recipe.shadow_opacity,
            blend="multiply",
            transform=_transform(x + 8, y + 10, shadow_w, shadow_h, recipe.shadow_rotation_deg),
        )
        for index in range(recipe.backing_count):
            bx = box.x_px - 8 * (index + 1)
            by = box.y_px - 6 * (index + 1)
            bw = box.w_px + 16 * (index + 1)
            bh = box.h_px + 12 * (index + 1)
            tone = recipe.backing_tones[index % len(recipe.backing_tones)]
            deg = recipe.backing_rotation_deg * (1 if index % 2 == 0 else -1)
            self._rect_shape(
                "plate",
                bx,
                by,
                bw,
                bh,
                group=f"plate:backing:{index}",
                tone=tone,
                z=base_z - 2 + index,
                opacity=recipe.backing_opacity,
                filter_=Filter(
                    kind="noise",
                    ink_hex=ink,
                    pitch_px=float(
                        self.presentation.recipes.surface[self.selected.surface].fiber_pitch_px
                    ),
                    alpha=float(
                        self.presentation.recipes.surface[self.selected.surface].fiber_alpha
                    ),
                ),
                transform=_transform(bx, by, bw, bh, deg),
            )
        clip = Clip(
            shape=ShapeGeometry(
                kind="polygon",
                points=_torn_points(
                    self.input_.id,
                    self.input_.seed,
                    "plate",
                    0,
                    drawn_w,
                    drawn_h,
                    recipe.clip_points,
                ),
                fill="paper",
            )
        )
        scale = stated(
            (native_w, native_h),
            (drawn_w, drawn_h),
            fit="cover",
            role="detail",
            reasons=(
                reason(
                    "image_sized",
                    "layout",
                    source=self.offer.id,
                    native_w=native_w,
                    native_h=native_h,
                    drawn_w=drawn_w,
                    drawn_h=drawn_h,
                ),
            ),
        )
        alt = self.offer.facts.alt or picture.caption or self.offer.facts.caption
        primitive = Primitive(
            type="picture",
            role="picture",
            tone="ink",
            x_px=x,
            y_px=y,
            w_px=drawn_w,
            h_px=drawn_h,
            alt=alt,
            src=picture.url,
            picture_item_id=self.offer.id,
            item_id=self.offer.id,
            group_id="sheet:plate",
            z=base_z + 3,
            picture_scale=scale,
            clip=clip,
            transform=_transform(x, y, drawn_w, drawn_h, angle),
        )
        self._add(primitive)
        self.reasons.append(
            reason(
                "plate_treatment",
                "layout",
                recipe=self.selected.plate,
                source=self.offer.id,
                rotation_deg=round(angle, 3),
                backings=recipe.backing_count,
            )
        )
        if "plate" in self.selected.seed_slots:
            self.reasons.append(
                reason(
                    "seed_applied",
                    "layout",
                    source=self.offer.id,
                    seed=self.input_.seed,
                    module="plate",
                    swing_deg=round(swing, 3),
                )
            )

    def palette_rail(self) -> None:
        recipe = self.presentation.recipes.palette_rail[self.selected.palette_rail]
        box = self._slot("palette")
        swatches = tuple(self.palette.swatches[: recipe.swatches])
        chip_w = recipe.chip_w_px if self.frame.frame_id == "a4" else recipe.phone_chip_w_px
        chip_h = recipe.chip_h_px if self.frame.frame_id == "a4" else recipe.phone_chip_h_px
        step = chip_w + recipe.chip_gap_px
        total_w = len(swatches) * step - recipe.chip_gap_px if swatches else 0
        start_x = box.x_px + max(0, (box.w_px - total_w) // 2)
        z = self._z("palette")
        for index, colour in enumerate(swatches):
            cx = start_x + index * step
            geom = ShapeGeometry(kind="polygon", points=_polygon(chip_w, chip_h), fill_hex=colour)
            self._shape(
                "palette",
                cx,
                box.y_px,
                chip_w,
                chip_h,
                group=f"palette:chip:{index}",
                tone="ink",
                shape=(geom,),
                z=z,
            )
            label = colour.upper()
            measured = measure_text(
                self.style, self.frame, self.roles.swatch, label, chip_w * 2, self.cuts
            )
            height = measured[1] if measured is not None else 13
            _lprim, lbox = self._text(
                self.roles.swatch,
                label,
                x=cx,
                y=box.y_px + chip_h + recipe.label_gap_px,
                width=chip_w,
                slot="palette",
                group=f"palette:label:{index}",
            )
            del height, lbox
        used_h = (
            chip_h + recipe.label_gap_px + int(self.style.types[self.roles.swatch].size_px * 1.3)
        )
        self._fit("palette", used_h, box.h_px)
        self.reasons.append(
            reason(
                "palette_rail",
                "layout",
                recipe=self.selected.palette_rail,
                swatches=len(swatches),
            )
        )

    def title_meta_deck(self) -> None:
        recipe = self.presentation.recipes.title[self.selected.title]
        del recipe
        facts = self.offer.facts
        box = self._slot("title")
        _prim, tbox = self._text(
            self.roles.title,
            facts.title or "",
            x=box.x_px,
            y=box.y_px,
            width=box.w_px,
            slot="title",
            group="title",
        )
        self._fit("title", tbox[3], box.h_px)
        sep = self.style.labels.get("section.meta_sep", " / ")
        meta = sep.join(part for part in facts.meta if part)
        if meta:
            box = self._slot("meta")
            _prim, mbox = self._text(
                self.roles.meta,
                meta,
                x=box.x_px,
                y=box.y_px,
                width=box.w_px,
                slot="meta",
                group="meta",
                tone="soft",
            )
            self._fit("meta", mbox[3], box.h_px)
        if facts.deck:
            box = self._slot("deck")
            _prim, dbox = self._text(
                self.roles.deck,
                facts.deck,
                x=box.x_px,
                y=box.y_px,
                width=box.w_px,
                slot="deck",
                group="deck",
            )
            self._fit("deck", dbox[3], box.h_px)


__all__ = [
    "SheetBuilderBase",
    "_Refuse",
    "_parse_instant",
    "_polygon",
    "_seed_float",
    "_torn_points",
    "_transform",
]
