"""One edition shape: how long the paper is, and how many reads its desk opens with.

Owner, D150/D151: every number the composer decides the paper's length with lives in the style's
`pages.shapes` row, keyed by the reader's own time (short, medium, long). A longer paper, or a
paper of more or fewer reads, is a style edit and never a code change.
"""

from __future__ import annotations

from typing import Self

from pydantic import Field, model_validator

from .common import CuratedModel
from .page_plan import EndMark


class FrameShape(CuratedModel):
    """How long one frame's paper is, and how many reads its desk opens with."""

    page_target: int = Field(
        default=0, ge=0, description="The pages this frame aims at; 0 states no budget."
    )
    reads_min: int = Field(default=2, ge=0, description="The reads a desk opens with, at least.")
    reads_max: int = Field(default=6, ge=0, description="The reads a desk opens with, at most.")


class EditionShape(CuratedModel):
    """One edition shape: the reader's length, as data (owner, D150/D151).

    The shape is keyed by the reader's own time (`preset.time`: short, medium or long) and states
    the paper's page target and its reads per frame. Every number the composer decides with lives
    here, so a longer or shorter paper, or a paper of more or fewer reads, is a style edit and
    never a code change. A shape that names no frame for the print frame takes the style's first
    frame's row (`Pages.shape`).
    """

    name: str = Field(default="", description="The shape's own label, for the colophon.")
    default_name: str = ""
    frames: dict[str, FrameShape] = Field(
        default_factory=dict, description="The page target and the reads, per frame id."
    )
    reading_fill: float = Field(
        default=0.75,
        ge=0,
        le=1,
        description=(
            "The share of a reading page that must hold ink: a read's last page under it states "
            "its air rather than printing a hole (owner, D138/D149)."
        ),
    )
    band_max: int = Field(
        default=3, ge=0, description="The stories one 'Also in' band may name (owner, D170)."
    )
    band_min_share: float = Field(
        default=0.18,
        ge=0,
        le=1,
        description="The hole, as a share of the sheet, a band needs before it bids.",
    )
    empty_floor: float = Field(
        default=0.25,
        ge=0,
        le=1,
        description=(
            "Design §13: no page but the paper's last may be emptier than this share of its "
            "working height. A read's last page under it re-cuts one page shorter (D183)."
        ),
    )
    band_max_per_edition: int = Field(
        default=2, ge=0, description="How many bands one edition may print (owner, D183)."
    )
    band_spread_gap: int = Field(
        default=1, ge=0, description="Pages this close to a band never take another (D183)."
    )
    band_max_share: float = Field(
        default=0.45,
        ge=0,
        le=1,
        description="The most of a page one band may take: structured, never overdone.",
    )
    blurb_min_chars: int = Field(
        default=80, ge=0, description="A blurb shorter than this cannot bid: no clean standfirst."
    )
    band_columns: dict[str, int] = Field(
        default_factory=lambda: {"a4": 2, "phone": 1},
        description=(
            "The band's cells across, per frame: two rows of stories on a sheet, one full-width "
            "story on a phone (owner, D182). A frame the row omits prints one column."
        ),
    )
    end_mark: EndMark | None = Field(
        default=None,
        description=(
            "How a cut story closes: the tombstone's size, ink, shape and air (owner, D138/D162). "
            "A shape that states none prints no mark."
        ),
    )
    section_end_lines: int = Field(
        default=3,
        ge=0,
        description=(
            "How many lines of the last page a section end may cost before the fuller paragraph "
            "end wins (owner, D149: 'a few lines')."
        ),
    )

    @model_validator(mode="after")
    def _reads_band_holds(self) -> Self:
        """A shape's read band is ordered, per frame: a minimum never beats its maximum."""
        for frame_id, numbers in self.frames.items():
            if numbers.reads_min > numbers.reads_max:
                raise ValueError(f"shape frame {frame_id!r}: reads_min exceeds reads_max")
        return self
