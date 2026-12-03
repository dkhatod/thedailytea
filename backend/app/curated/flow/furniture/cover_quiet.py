"""The quiet cover's fold: the phone's own type step and the day's honest tenants.

A quiet day spends no contents page: the cover is the whole front matter. On a narrow frame
the lead gets its own type step (the style's `cover-quiet-phone`), never the a4 display step;
under the lead the fold names the day's single active desk with its page, the shared quiet
sentence, and the minutes. The words come from the plan's desks, never from this module.
"""

from __future__ import annotations

from app.curated.contracts.style import Frame, Style

from .covers import CoverLayout

#: The width under which a frame is narrow (the owner's 400 px rule, as `_head` reads it).
NARROW_FRAME_PX = 400

#: The phone's own quiet lead block: the style's `cover-quiet-phone` type step, not the a4
#: display step. A 78 px display title in a 342 px measure was the "horrible" pair (Luna,
#: r9); the owner ruled the phone gets its own step.
QUIET_PHONE_BLOCK = "cover-quiet-phone"


def quiet_block(style: Style, layout: CoverLayout, frame: Frame) -> str | None:
    """The phone's quiet lead block, or None to use the layout's own."""
    if (
        layout.name == "quiet"
        and frame.width_px < NARROW_FRAME_PX
        and QUIET_PHONE_BLOCK in style.blocks
    ):
        return QUIET_PHONE_BLOCK
    return None


