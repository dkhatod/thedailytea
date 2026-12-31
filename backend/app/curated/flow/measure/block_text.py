"""A block's text part: the role it prints in, its lines, its drop cap and its vertical run.

Split out of `flow/block_parts.py` at the 700-line ceiling; that module imports these back, so
every caller and every reason code it states are unchanged.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import TYPE_CHECKING

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import LedgerNumber
from app.curated.contracts.page_plan import PrimitiveRole, TextLine
from app.curated.contracts.style import Primitive as StylePrimitive
from app.curated.contracts.style import Style
from app.curated.contracts.type_spec import TypeSpec
from app.curated.typeset import (
    GLYPH_MISSING,
    Cut,
    balance_lines,
    break_lines,
    fit_lines,
    widest_piece_px,
    width_px,
)
from app.curated.typeset.lines import Line, fits_unbroken

from ..placement_errors import FlowError

if TYPE_CHECKING:  # a cycle, broken where it is only a name
    from ..block_parts import BlockContext, Part


def _text_role(primitive: StylePrimitive, ctx: BlockContext) -> PrimitiveRole:
    """A real item's title slot stays a headline regardless of its type treatment."""
    # The tables are `blocks.py`'s: it imports this module, so they are read at call time.
    from ..block_parts import ROLE_BY_TYPE, UNKNOWN_ROLE

    if (
        ctx.item is not None
        and primitive.text == "{item.title}"
        and ctx.values.get("item.title") == ctx.item.title
    ):
        return "title"
    return ROLE_BY_TYPE.get(primitive.style or "body", UNKNOWN_ROLE)


def _text(
    style: Style,
    primitive: StylePrimitive,
    ctx: BlockContext,
    w_px: int,
    cuts: Mapping[str, Cut],
    glue: int,
    sink: list[Reason],
) -> Part | None:
    # `blocks.py` imports this module; the names it owns are read here, at call time.
    from ..block_parts import TONE_BY_ROLE, Part, _distinct, _up, fill

    role_name = primitive.style or "body"
    base = style.types.get(role_name)
    if base is None:
        raise FlowError(f"the style has no type role `{role_name}`")
    # The frame's own cell for the role (the token sheet's device column), else the style's.
    spec = ctx.type_scale.spec(role_name, base)
    font = style.fonts[spec.cut]
    cut_id = font.metrics_id
    limits: list[Reason] = []
    numbers: list[LedgerNumber] = []
    words = fill(primitive.text or "", ctx.values, findings=limits, numbers=numbers)
    sink.extend(limits)
    if not words:
        return None
    factor = ctx.type_scale.of(font.family)
    # A half pixel is real type (the sheet's 10.5 label, 13.5 byline), and Python's round()
    # is a banker's round: round(10.5) is 10, which put a label under the furniture floor.
    size_px = _half_up(spec.size_px * factor)
    line_px = int(_half_up(spec.line_px * factor))
    # Small caps are capitals at the stated size: the face ships no small-cap cut, and the
    # reader draws the plan's words as it gets them (plan §8.0, the owner's decision).
    if spec.caps:
        words = words.upper()
    tracking = spec.tracking_px or 0.0
    if primitive.writing_mode == "vertical":
        return _vertical(
            primitive,
            words,
            cuts[cut_id],
            cut_id,
            size_px,
            line_px,
            tracking,
            spec,
            ctx,
            glue,
            sink,
            w_px,
        )
    if spec.sizes:
        # A display row states its own ladder (r7's marquee title); it is a choice by data, and
        # the measure law still holds: the ladder picks a size, and a piece the measure cannot
        # hold steps that size down before a single line is broken. Breaking first and stepping
        # after left "Apoth ecary" in a band title (the anime desk's own test).
        piece_px = widest_piece_px(words, cuts[cut_id], size_px, tracking)
        if piece_px > w_px > 0:
            size_px = fit_lines(
                words, cuts[cut_id], size_px, w_px, tracking_px=tracking, findings=limits
            )[0]
        lines = break_lines(
            words, cuts[cut_id], size_px, w_px, tracking_px=tracking, findings=limits
        )
    else:
        # **A word is never cut** (the measure law). The size comes from the style and the
        # measure from the block; nothing compared them, so a 44 px head in a 141 px column set
        # "Verstapp/en" and "Cal/ifornia". `fit_lines` returns the size *and* the lines it set,
        # so the height this block reports below is counted from the type it will really print —
        # stepping the size after the height was counted is what made a page unsettable twice.
        #
        # `line_px` is deliberately left at the style's leading: the type steps down inside the
        # leading the designer set, which is a smaller head on the same rhythm, never a new one.
        size_px, lines = fit_lines(
            words, cuts[cut_id], size_px, w_px, tracking_px=tracking, findings=limits
        )
    if spec.sizes and spec.lines is not None:
        # A display row's fit ladder (r7's marquee title): the first size whose words fit
        # the cap at this measure wins, so the title steps down instead of being cut.
        for trial in spec.sizes:
            candidate = _half_up(trial * factor)
            if candidate == size_px:
                continue
            # A rung may not win by cutting a word: `break_lines` obeys the measure, so a
            # too-big candidate "fits" the line cap only by splitting "Apothecary" in two.
            # The ladder is a *smaller* head on the same rhythm, never a broken word.
            if not fits_unbroken(words, cuts[cut_id], candidate, w_px, tracking):
                continue
            measured = break_lines(
                words, cuts[cut_id], candidate, w_px, tracking_px=tracking, findings=[]
            )
            if len(measured) <= spec.lines:
                size_px = candidate
                line_px = int(_half_up(candidate + (spec.line_px - spec.size_px)))
                lines = measured
                break
    if len(lines) > 1 and (
        primitive.text in ("{item.title}", "{cast.title}") or role_name == "heading"
    ):
        lines = balance_lines(words, cuts[cut_id], size_px, w_px, tracking_px=tracking)
    initial_text: str | None = None
    initial_w_px: int | None = None
    initial_font_px: float | None = None
    indents = [0] * len(lines)
    if spec.initial_lines is not None and lines:
        cap_font = _initial_font_px(cuts[cut_id], line_px, size_px, spec.initial_lines)
        lines, initial_text, initial_w_px, head = _reserve_initial(
            lines, words, cuts[cut_id], size_px, tracking, w_px, spec.initial_lines, cap_font
        )
        initial_font_px = cap_font
        gap = math.ceil(size_px / 2)
        indents = [
            initial_w_px + gap if initial_w_px is not None and index < head else 0
            for index in range(len(lines))
        ]
    role = _text_role(primitive, ctx)
    return Part(
        type="text",
        role=role,
        tone=primitive.tone or TONE_BY_ROLE[role],
        cut=cut_id,
        size_px=size_px,
        line_px=line_px,
        caps=spec.caps,
        tracking_px=spec.tracking_px,
        initial_lines=spec.initial_lines,
        initial_text=initial_text,
        initial_w_px=initial_w_px,
        initial_font_px=initial_font_px,
        group_id=primitive.group,
        w_px=w_px,
        height_px=(
            len(lines) * line_px
            if spec.box_pad_px is None
            else int(_half_up(len(lines) * size_px + spec.box_pad_px))
        ),
        glue_px=glue,
        align=primitive.align,
        lines=tuple(
            TextLine(text=line.text, width_px=_up(line.width_px), indent_px=indents[number])
            for number, line in enumerate(lines)
        ),
        finding=next((one for one in limits if one.code != GLYPH_MISSING), None),
        glyphs=tuple(one for one in limits if one.code == GLYPH_MISSING),
        numbers=_distinct(numbers),
    )


def _vertical(
    primitive: StylePrimitive,
    words: str,
    cut: Cut,
    cut_id: str,
    size_px: float,
    line_px: int,
    tracking: float,
    spec: TypeSpec,
    ctx: BlockContext,
    glue: int,
    sink: list[Reason],
    w_px: int,
) -> Part | None:
    """A text part set down the box: one glyph per line, fitted to the room it stands in.

    A vertical title is a spine, not a wrapped sentence: every glyph takes its own line, so
    the part's height is its length and its width is its widest glyph. The size steps down
    until the column fits the box it was given, and the reason states the room it could not
    hold. No reader change: a line is already one block span, so the reader draws the lines
    the composer measured (§8.0, the plan is measured).
    """
    # `blocks.py` imports this module; the names it owns are read here, at call time.
    from ..block_parts import TONE_BY_ROLE, VERTICAL_FLOOR_PX, Part, _up

    glyphs = [char for char in words if not char.isspace()]
    if not glyphs:
        # A spine whose fact is absent prints no text and states the absence: a romanised
        # title standing in for a native one would be a claim the facts do not hold.
        sink.append(
            Reason(
                kind="facts",
                code="native.absent",
                params={"series_id": str(ctx.values.get("entry.series_id", ""))},
            )
        )
        return None
    room = ctx.box_h_px
    stated_size, stated_line = size_px, line_px

    def widest(size: float) -> int:
        return max(_up(width_px(char, cut, size) + tracking) for char in glyphs)

    while (
        room
        and (len(glyphs) * line_px > room or (w_px > 0 and widest(size_px) > w_px))
        and size_px > VERTICAL_FLOOR_PX
    ):
        size_px = max(VERTICAL_FLOOR_PX, size_px - 0.5)
        scaled = int(_half_up(stated_line * size_px / stated_size))
        line_px = max(1, scaled, math.ceil(size_px))
    if room and len(glyphs) * line_px > room:
        sink.append(
            Reason(
                kind="limit",
                code="typeset.vertical_overflow",
                params={"glyphs": len(glyphs), "room_px": room, "line_px": line_px},
            )
        )
    widths = [_up(width_px(char, cut, size_px) + tracking) for char in glyphs]
    role = _text_role(primitive, ctx)
    return Part(
        type="text",
        role=role,
        tone=primitive.tone or TONE_BY_ROLE[role],
        cut=cut_id,
        size_px=size_px,
        line_px=line_px,
        caps=spec.caps,
        tracking_px=spec.tracking_px,
        group_id=primitive.group,
        w_px=max(widths),
        height_px=len(glyphs) * line_px,
        glue_px=glue,
        align=primitive.align,
        vertical=True,
        lines=tuple(
            TextLine(text=char, width_px=width) for char, width in zip(glyphs, widths, strict=True)
        ),
    )


#: The cap ratio a table that states none is measured with: the house body face's own
#: (Newsreader 1340/2000). A table read from a file states `cap_height`; this is only the
#: last resort for a table generated before the metric existed.
FALLBACK_CAP_RATIO = 0.67


def _initial_font_px(cut: Cut, line_px: int, size_px: float, initial_lines: int) -> float:
    """The cap's drawn size: its ink spans the lines, by the face's own cap-height metric.

    A drop cap is a typographer's measure, not `size * lines`: the ink is `cap_ratio * font`
    tall, and it must reach from line 1's cap height to line N's baseline, which is
    `(N - 1) * line_px + cap_ratio * size` below the ink's top. Solving for the font gives
    this; no literal ratio is assumed when the cut states its own (NR1d item 0b).
    """
    ratio = cut.cap_ratio or FALLBACK_CAP_RATIO
    return round(((initial_lines - 1) * line_px + ratio * size_px) / ratio, 2)


def _reserve_initial(
    lines: list[Line],
    words: str,
    cut: Cut,
    size_px: float,
    tracking_px: float,
    w_px: int,
    initial_lines: int,
    cap_font_px: float,
) -> tuple[list[Line], str | None, int | None, int]:
    """The drop cap and the lines beside it: its own box, and the first lines clear of it.

    The cap is carved out of the words and measured at its drawn size; the first
    `initial_lines` lines break at the narrower measure and state the cap's width as their
    indent, so no glyph of the cap can touch body ink. The rest of the paragraph keeps the
    column's full measure. Returns the lines, the cap's letter and measured width, and how
    many lines stand beside it.
    """
    initial = words[0]
    rest = words[1:].lstrip()
    if not rest:
        return lines, None, None, 0
    cap_px = math.ceil(width_px(initial, cut, cap_font_px) + tracking_px * len(initial))
    room = max(1, w_px - cap_px - math.ceil(size_px / 2))
    narrow = break_lines(rest, cut, size_px, room, tracking_px=tracking_px, findings=[])
    head = narrow[:initial_lines]
    tail_words = " ".join(one.text for one in narrow[initial_lines:])
    if not tail_words:
        return list(head), initial, cap_px, len(head)
    tail = break_lines(tail_words, cut, size_px, w_px, tracking_px=tracking_px, findings=[])
    return [*head, *tail], initial, cap_px, len(head)


def _half_up(value: float) -> float:
    """The nearest half pixel, rounding .5 up: the sheet states 10.5 and 13.5, and they stay."""
    return math.floor(value * 2 + 0.5) / 2
