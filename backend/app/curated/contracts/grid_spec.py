"""One frame's grid: its page box, columns, margins and reader selection width."""

from __future__ import annotations

from pydantic import Field, model_validator

from .common import CuratedModel
from .tokens_error import TokenError


class Grid(CuratedModel):
    """One frame's geometry and viewport threshold: page, margins, columns, insets, folio."""

    width_px: int = Field(gt=0)
    height_px: int = Field(gt=0)
    margin_left_px: int = Field(ge=0)
    margin_right_px: int = Field(ge=0)
    margin_top_px: int = Field(ge=0)
    margin_bottom_px: int = Field(ge=0)
    columns_px: list[int] = Field(min_length=1)
    gutter_px: int = Field(ge=0)
    line_px: int = Field(gt=0)
    folio_bottom_px: int = Field(gt=0)
    min_width_px: int = Field(ge=0)
    insets: dict[str, dict[str, int]] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _columns_fill_the_content_width(self) -> Grid:
        content = self.width_px - self.margin_left_px - self.margin_right_px
        gaps = self.gutter_px * (len(self.columns_px) - 1)
        if sum(self.columns_px) + gaps != content:
            raise TokenError(
                f"columns {self.columns_px} and {gaps} px of gutters do not fill {content}"
            )
        return self
