"""The breadth monument: the count at display scale beside one tall tick per newsroom.

One job: draw the lead's poster numeral and its gauge, or state that the ticks do not fit.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.desk_records import RoomSpec
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Frame, Style

from .form_primitives import _text, _width, line_px_for
from .room_support import _bars, _row, _shape

#: The same for Fraunces' lining figures, which stand taller than the capitals' ink box
#: (measured on the 14 monument, 6 December: ink at 0.14 to 0.85 of the box).
_DIGIT_TOP, _DIGIT_BOTTOM = 0.14, 0.85


def _monument(
    out: list[Primitive],
    style: Style,
    spec: RoomSpec,
    numeral_type: str,
    outlets: Sequence[str],
    *,
    x0: int,
    w: int,
    y: int,
    frame: Frame,
) -> tuple[int, str]:
    """The breadth as the page's poster: the count at display scale, one tall tick per newsroom.

    The ticks stand beside the numeral and as tall as its ink, so the number can be checked by
    counting. When the numeral leaves the ticks less than `monument_min_pitch_px` each, nothing
    is drawn and (0, "") is returned (the caller states why). Returns the height spent and the
    arrangement that fit (`beside`, or `stacked` when the frame is too narrow for it).
    """
    size, _, cut = _row(style, numeral_type, "title", frame=frame)
    n, text = len(outlets), str(len(outlets))
    numeral_w = _width(text, cut, size)
    ink_top, ink_bottom = round(_DIGIT_TOP * size), round(_DIGIT_BOTTOM * size)
    high = ink_bottom - ink_top
    for arrangement in spec.monument_arrangements:
        beside = arrangement == "beside"
        room_w = w - numeral_w - spec.monument_gap_px if beside else w
        pitch = room_w // n
        if pitch < spec.monument_min_pitch_px:
            continue
        pitch = min(pitch, spec.monument_max_pitch_px)
        tick = max(1, round(pitch * spec.monument_bar_share))
        out.append(
            _text(
                "title", text, x=x0, y=max(0, y - ink_top), w=numeral_w,
                h=round(line_px_for("title", size)),
                size=size, cut=cut, tone="accent", group="room:numeral",
            )
        )  # fmt: skip
        tick_x = x0 + numeral_w + spec.monument_gap_px if beside else x0
        tick_y = y if beside else y + high + spec.monument_gap_px // 2
        tick_h = high if beside else spec.monument_stack_px
        out.append(
            _shape(
                _bars(n, tick=tick, gap=pitch - tick, high=tick_h),
                x=tick_x, y=tick_y, w=n * pitch - (pitch - tick), h=tick_h, group="room:gauge",
            )
        )  # fmt: skip
        spent = (tick_y - y) + tick_h if not beside else high
        return spent + 18, arrangement
    return 0, ""
