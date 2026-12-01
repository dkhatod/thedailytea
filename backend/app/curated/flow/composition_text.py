"""Measure one block text and convert a part to a plan primitive."""

from __future__ import annotations

from app.curated.contracts.block_language import Primitive as StylePrimitive
from app.curated.contracts.facts import Entry
from app.curated.contracts.page_plan import Primitive, TextLine
from app.curated.flow.blocks import Part

from .composition_effects import compile_effects
from .composition_facts import token_for
from .composition_types import Scene
from .errors import FlowError
from .form_primitives import DISPLAY_TRACKING, _lines, _text


def emit(
    primitive: object,
    scene: Scene,
    part: Part | Primitive | None,
    *,
    entry: Entry | None,
) -> list[Primitive]:
    """Convert one measured part to a plan primitive with its effects applied."""

    if not isinstance(primitive, StylePrimitive):
        raise FlowError("a composition holds only typed primitives")
    if part is None:
        return []
    return [
        compile_effects(
            primitive,
            part,
            style=scene.style,
            direction=scene.direction,
            frame=scene.frame,
            entry=entry,
            token=token_for(scene.style, scene.route),
            desk_id=scene.route.desk_id,
        )
    ]


def cut_and_lines(text: str, w_px: int, sizes: tuple[int, ...], cut: str) -> tuple[int, ...]:
    """Let a long title keep its words by stepping the style's ladder down."""
    trial = list(sizes)
    while True:
        lines = _lines(text, w_px, trial[-1], cut, DISPLAY_TRACKING, limit=2)
        if not lines or all(line.width_px <= w_px - 8 for line in lines):
            return tuple(trial)
        if trial[0] <= 24:
            return tuple(trial)
        trial = [max(24, size - 2) for size in trial]


def text_part(
    scene: Scene,
    *,
    role: str,
    text: str,
    x: int,
    y: int,
    w: int,
    h: int,
    size: int,
    cut: str,
    tracking: float | None = None,
    lines: list[TextLine] | None = None,
    tone: str = "chalk",
    caps: bool = False,
    align: str = "left",
    group: str | None = None,
    franchise: str = "",
    slot: str | None = None,
    src: str | None = None,
    primitive: object | None = None,
) -> list[Primitive]:
    """One measured label, title or masthead, compiled from its block primitive."""
    part = _text(
        role,
        text,
        x=x,
        y=y,
        w=w,
        h=h,
        size=size,
        cut=cut,
        tone=tone,
        slot=slot,
        franchise=franchise,
        group=group,
        caps=caps,
        lines=lines,
        src=src,
        tracking=tracking,
        align=align,
    )
    if primitive is None:
        from app.curated.contracts.block_language import Primitive as StylePrimitive

        primitive = StylePrimitive(type="text", style=role, text=text)
    return emit(primitive, scene, part, entry=scene.rows[0])


def furniture_text(primitive: object, scene: Scene) -> list[Primitive]:
    """A top-level text primitive outside a lockup is furniture, not a band."""

    if not isinstance(primitive, StylePrimitive):
        raise FlowError("a composition holds only typed primitives")
    return text_part(
        scene,
        role=primitive.style or "label",
        text=str(scene.values.get(primitive.text.strip("{}") if primitive.text else "", "")),
        x=0,
        y=0,
        w=scene.frame.width_px,
        h=12,
        size=9,
        cut="newsreader-400-opsz16",
    )
