"""One edition shape: how long the paper is, and how many reads its desk opens with.

Owner, D150/D151: every number the composer decides the paper's length with lives in the style's
`pages.shapes` row, keyed by the reader's own time (short, medium, long). A longer paper, or a
paper of more or fewer reads, is a style edit and never a code change.
"""

from __future__ import annotations

from typing import Literal, Self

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


class BandForm(CuratedModel):
    """One form a page end's count band may take (ADR-0114's candidate mechanism, banded).

    A form states the hole it needs (`min_share`..`max_share`) and the material it needs
    (`picture`, `without_picture`); a page-end chooses the highest `preference` whose needs
    hold and which this edition has not printed yet. A new form is a row, never a branch.
    """

    name: str = Field(min_length=1, description="The form's own name, for the reason.")
    min_share: float = Field(ge=0, le=1, description="The smallest hole this form takes.")
    max_share: float = Field(ge=0, le=1, description="The largest hole this form takes.")
    preference: int = Field(default=0, description="Higher wins when two forms both fit.")
    columns: int = Field(default=2, ge=1, le=4, description="The cells across it asks for.")
    brief_lines: int = Field(default=2, ge=1, le=5, description="The excerpt's line count.")
    picture: bool = Field(default=False, description="Prints the first story's own clean picture.")
    without_picture: bool = Field(
        default=False, description="Only when the page above the hole prints no picture."
    )
    rows: int = Field(
        default=0, ge=0, le=3, description="One-line story rows under a spotlight's picture."
    )
    rows_brief_lines: int = Field(
        default=1,
        ge=1,
        le=3,
        description="The line count of the one-line excerpts under a spotlight's picture.",
    )
    anchor: Literal["after", "foot"] = Field(
        default="foot",
        description=(
            "Where the band stands: a list is furniture and anchors to the foot; a spotlight "
            "is a story module and follows the coda, as the reference's card does."
        ),
    )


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
    band_pool: int = Field(
        default=12,
        ge=1,
        description=(
            "The ranked stories a band may choose its cells from. `band_max` is how many it "
            "names; the band measures which of the pool fit the cell it is given, so a pool "
            "no deeper than `band_max` lets three long-sentenced stories ranked first starve "
            "a hole the material could fill (2 Dec, a4 p7)."
        ),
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

    def band_ration(self, frame_id: str, print_frame_id: str) -> int:
        """The bands this frame may print: the edition's ration at the density of the print frame.

        The ration is a density (2 bands over the 25 pages of the print frame). A frame that
        prints more pages for the same paper (the phone, 45) takes the same density, so its
        longer pages are not left to their air for want of a band that the A4 would have had.
        """
        own = self.frames.get(frame_id)
        base = self.frames.get(print_frame_id)
        if own is None or base is None or not base.page_target:
            return self.band_max_per_edition
        scaled = self.band_max_per_edition * own.page_target / base.page_target
        return max(self.band_max_per_edition, round(scaled))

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
        default_factory=lambda: {"a4": 3, "phone": 1},
        description=(
            "The most band cells a frame allows: a sheet may print three across, a phone one "
            "full-width story (owner, D182). A form's own columns are capped by this row."
        ),
    )
    balance_share: float = Field(
        default=0.45,
        ge=0,
        le=1,
        description=(
            "A read's last page emptier than this share of the sheet is balanced against its "
            "penultimate page first: whole items move back, no word lost (owner, D221)."
        ),
    )
    own_picture_min_px: int = Field(
        default=120,
        ge=0,
        description="The least height an article's own page-end picture must earn (D221).",
    )
    band_forms: list[BandForm] = Field(
        default_factory=list,
        description=(
            "The forms a page end's band may take, tried by preference (ADR-0114). Empty "
            "states no family; a shape that names none prints no forms."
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
