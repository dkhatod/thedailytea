"""Frames, type tables and tokens: the page shapes the style composes for.

`style.py` is the top-level style contract; this module is its frame and type
data (plan §2.6, §2.7, §12): one frame per page shape, the role table a frame
sets, and the colour and space tokens the paper shares.
"""

from __future__ import annotations

from typing import Self

from pydantic import Field, model_validator

from .common import CuratedModel, Dpi, Px
from .token_values import Tokens as Tokens  # re-exported for existing callers
from .type_scale import TypeScale

#: How much of the page a page that prints no running head takes back (page kit §2, §7.6).
#: A body page is the frame's margins; the cover, the contents and a back cover are whole
#: pages and print neither a running head nor a foot.
PAGE_ROLES = ("body", "cover", "contents", "back")


class Inset(CuratedModel):
    """How far a page's content box stands from the page's top and foot, in px.

    These are the page's own edges, not the flow's: `top_px` is measured from the page's top
    edge and `bottom_px` from its foot, exactly as the mockup states `data-inset="56 74 30
    74"` (56 px from the top, 30 px from the foot). A page that prints no running head — the
    cover, the contents and a back cover — takes back the band the head would have used, so
    its box is 56 px from the top and 30 px from the foot while a body page's is 56 and 104.
    """

    top_px: Px
    bottom_px: Px


class Frame(CuratedModel):
    """One page shape the style composes for: A4 desktop, or the phone (plan §2.7).

    The columns are the frame's own. `flow.js` hard-codes two of 306 px; the port
    reads them here, so a five-column front is data and not a code change.
    """

    frame_id: str = Field(min_length=1)
    width_px: Px
    height_px: Px
    min_width_px: Px
    dpi: Dpi = 96
    margin_left_px: Px
    margin_right_px: Px
    margin_top_px: Px
    margin_bottom_px: Px
    columns_px: list[Px] = Field(min_length=1)
    gutter_px: Px
    line_px: Px
    type_scale: TypeScale = Field(
        default_factory=TypeScale,
        description=(
            "The frame's own type table (§12): a role's size, leading and tracking on this "
            "device, read from the token sheet. Empty on A4, which sets the style's roles."
        ),
    )
    folio_bottom_px: Px = Field(
        default=34,
        description=(
            "How far the folio stands from the page's foot: a grid value, not a constant, "
            "because a phone's foot is closer to the edge than a sheet's."
        ),
    )
    insets: dict[str, Inset] = Field(
        default_factory=dict,
        description=(
            "How far each page's content box stands from the page's top and foot, by page "
            "role: `body`, `cover`, `contents` and `back` (page kit §2, §7.6). A role "
            "without one is computed from the frame's margins, which is a body page."
        ),
    )

    @property
    def content_px(self) -> int:
        """The width the columns and their gutters must fill exactly."""
        return self.width_px - self.margin_left_px - self.margin_right_px

    @model_validator(mode="after")
    def _columns_fill_the_content_width(self) -> Self:
        """One rule: the columns and gutters add up to the content width."""
        gaps = self.gutter_px * (len(self.columns_px) - 1)
        if sum(self.columns_px) + gaps != self.content_px:
            raise ValueError(
                f"columns {self.columns_px} and {gaps} px of gutters do not fill "
                f"the content width {self.content_px}"
            )
        return self


def check_frame_selection(frames: list[Frame]) -> list[Frame]:
    thresholds = [frame.min_width_px for frame in frames]
    if len(set(thresholds)) != len(thresholds):
        raise ValueError("frame selection thresholds must be unique")
    if thresholds.count(0) != 1:
        raise ValueError("frame selection needs exactly one frame covering zero")
    return frames
