"""A board: the material a board prints, the boxes it may fill, and the rules it obeys.

A board is what a desk prints when its material is **pictures with a name** (ADR-0134 §1.5): a
shelf of dishes, a wall of posters, a set of films, a week of covers. Nothing here names a desk, a
source or a shape, so the second desk to want a board is a style row and not a module.

Three owners, and the split is the whole point:

- **the material** states what one item offers: the picture's own aspect, the narrowest print width
  its pixels honestly hold (ADR-0094), and the height its title and blurb take at each candidate
  width. Facts, measured once by the caller.
- **the layout** asks: `pack_page` is handed a box and a set of rules and answers with boxes.
- **the rules** are the numbers a designer tunes, so they are a style row (`forms.json` `board`).

The packer is pure: no fonts, no pictures, no I/O, no clock. It never crops a picture (the image box
is the aspect the material states), never upscales a picture past its ceiling, never overlaps two
cells, and never shrinks a cell to make one fit. When nothing fits it states why, and the rest
continue on the next page.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .common import CuratedModel, Px, Reason

#: A picture's frame as `width / height`. A tall portrait is under 1, a strip is 4 or more.
type Aspect = Annotated[float, Field(gt=0, le=40)]

#: The widths a caller may measure a text block at. One measurement per column width it may use.
type WidthTable = dict[Px, Px]


class BoardBox(CuratedModel):
    """The area one page gives a board: the body box, in the frame's own pixels."""

    w: Px
    h: Px

    @model_validator(mode="after")
    def _box_holds_a_cell(self) -> BoardBox:
        if self.w < 1 or self.h < 1:
            raise ValueError("a board box states a width and a height")
        return self


class BoardEntry(CuratedModel):
    """One item as a board sees it: what its picture holds, and what its words cost.

    A source of no picture states `aspect=None` and the packer refuses it: a board is a picture
    shelf, and a text item belongs in a row, a brief or a read.
    """

    item_id: str = Field(min_length=1)
    order: Annotated[int, Field(ge=1)] = Field(
        description="The item's place in the desk's order, 1-based. The board places in this order."
    )
    aspect: Aspect | None = Field(
        default=None,
        description="The picture's true frame, width over height. Never a crop: the board fits the "
        "picture's own shape, and the layout changes when it does not fit.",
    )
    ceiling_w: Px | None = Field(
        default=None,
        description=(
            "The widest print width the picture's pixels honestly hold (ADR-0094's ladder: a "
            "picture prints at its own size and is never upscaled). A column wider than this may "
            "not print it, and a narrower column always may: printing smaller spends fewer pixels."
        ),
    )
    blocks: WidthTable = Field(
        default_factory=dict,
        description=(
            "The measured height of this cell's words at each candidate width: title lines plus "
            "the blurb where the source stated one. Measured by the caller, because the packer "
            "owns no faces."
        ),
    )

    def block_h(self, width: int) -> int:
        """The words' height at `width`: the nearest measured width at or above it.

        A width the caller did not measure is a width the board may not use: the answer is the
        closest measurement *at or above* the column, and zero when every measurement is narrower
        (the caller then states the gap as `absent`). Never a guess from a character count.
        """
        if not self.blocks:
            return 0
        at_or_above = [w for w in self.blocks if w >= width]
        if at_or_above:
            return self.blocks[min(at_or_above)]
        return max(self.blocks.values())


class BoardInsets(CuratedModel):
    """The board's own margins, in the frame's pixels. One number per edge, and zero by default.

    A board that states none fills the box it is handed: the page's own margins stay the page's.
    A board that states them insets itself inside that box, which is how one desk prints a board to
    the trim while another prints it in the measure, from the same algorithm and two rows.
    """

    top: Px = 0
    right: Px = 0
    bottom: Px = 0
    left: Px = 0


class BoardRules(CuratedModel):
    """The board's numbers: one row a designer tunes, keyed in `forms.json` as `board`.

    A board is filled by **bands**: a contiguous run of pictures is scaled so the run's pictures,
    their frames and their gutters **exactly fill the measure**, which is why a band has no
    horizontal gap anywhere. The band's height is therefore not chosen, it is *found*:

        H = (W - 2·border·k - gutter·(k-1)) / (a_1 + … + a_k)

    What a designer chooses is the **rhythm** the bands keep, the **space** around and between
    them, whether a picture is **framed**, and the weights the filling minimizes.
    """

    margins: BoardInsets = Field(
        default_factory=BoardInsets,
        description="The board's own inset inside the box it is handed: zero fills the box.",
    )
    gutter_px: Px = Field(default=16, description="The air between two pictures in one band.")
    band_gap_px: Px = Field(default=18, description="The air between two bands.")
    block_gap_px: Px = Field(
        default=7, description="The air between a picture's foot and the first line of its words."
    )
    border_px: Px = Field(
        default=0,
        description=(
            "The frame drawn around each picture, per side. A frame is part of the band's own "
            "measure, so a framed board is narrower per picture and still fills exactly: the "
            "algorithm reads the same equation with one term more."
        ),
    )
    border_tone: str = Field(
        default="hair",
        min_length=1,
        description=(
            "The rule tone the frame is drawn in: a token name the page resolves, so a board's "
            "frames follow the stock they print on."
        ),
    )
    band_targets: tuple[Px, ...] = Field(
        default=(300, 210, 210, 170),
        min_length=1,
        description=(
            "The heights the bands are asked to keep, in order and cycled: the first band is the "
            "page's opening and takes the first target, the next band the second, and so on. A "
            "descending row reads as a magazine falling away from its lead; a flat row reads as a "
            "contact sheet. The filling never forces a band to its target: it prices the distance."
        ),
    )
    min_cell_w: Px = Field(
        default=120,
        description=(
            "Narrower than this a cell's words have no measure worth reading, so a band that would "
            "make a picture narrower is not a band the board will print."
        ),
    )
    max_band_cells: Annotated[int, Field(ge=1, le=8)] = Field(
        default=5,
        description=(
            "The most pictures one band may hold. A band is one rhythm; past five pictures the "
            "band reads as a row of stamps, and the search space stops being worth the walk."
        ),
    )
    fill_weight: Annotated[float, Field(ge=0, le=20)] = Field(
        default=3.0,
        description=(
            "What a page pays for the air it leaves at its foot, as that air's share of the "
            "page. Three makes a band that fits the rhythm but ends the page at two thirds cost "
            "more than a band that misses the rhythm by a fifth: a board fills its page, and a "
            "look that does not fill is a look that pays. Zero lets a page end on air."
        ),
    )
    deviation_power: Annotated[float, Field(ge=1, le=4)] = Field(
        default=2.0,
        description=(
            "How hard a band is punished for missing its target, as `|H - target| / target` raised "
            "to this power. Two is the row that pays a band twice as much for missing by twice as "
            "much, which is the shape a reader's eye actually feels."
        ),
    )
    evenness_weight: Annotated[float, Field(ge=0, le=4)] = Field(
        default=0.6,
        description=(
            "What a band pays for a ragged foot: the spread of the words under its pictures, over "
            "its target height. Zero lets a band's blocks end wherever they end."
        ),
    )

    @model_validator(mode="after")
    def _a_band_can_be_built(self) -> BoardRules:
        if min(self.band_targets) < 40:
            raise ValueError("a band target under 40 px leaves no measure for a picture")
        return self

    def measure(self, box: BoardBox) -> tuple[int, int, int, int]:
        """The area the bands fill: `(x, y, width, height)` after the board's own margins."""
        return (
            self.margins.left,
            self.margins.top,
            max(1, box.w - self.margins.left - self.margins.right),
            max(1, box.h - self.margins.top - self.margins.bottom),
        )


class BoardCell(CuratedModel):
    """One placed cell: the picture's box, the words' height, and where they both sit."""

    item_id: str = Field(min_length=1)
    x: Px
    y: Px
    w: Px = Field(gt=0)
    h_px: Px = Field(gt=0, description="The picture's box height, from the picture's own aspect.")
    block_h: Px = Field(ge=0, description="The words under the picture.")
    band: Annotated[int, Field(ge=0)] = Field(description="Which band on the page holds it.")
    index: Annotated[int, Field(ge=0)] = Field(description="Its place in that band, left to right.")
    frame_px: Px = Field(
        default=0,
        description="The frame drawn outside this picture, per side, in the band's measure.",
    )
    tone: str = Field(default="hair", description="The rule tone the frame is drawn in.")

    @property
    def bottom(self) -> int:
        """The foot of the whole cell: the picture, its words, and no air between them."""
        return self.y + self.h_px + self.block_h


class BoardBand(CuratedModel):
    """One band: the run it prints, the height it was scaled to, and what that cost."""

    index: Annotated[int, Field(ge=0)]
    start: Annotated[int, Field(ge=0)] = Field(
        description="The first item's place in the desk order."
    )
    cells: Annotated[int, Field(ge=1)]
    target_px: Px = Field(description="The height the rhythm asked for.")
    height_px: Px = Field(
        gt=0, description="The height the band was scaled to, to fill the measure."
    )
    cost: float = Field(ge=0, description="What the filling paid for this band, in its own units.")
    foot_px: Px = Field(description="The band's deepest cell foot: picture, gap and words.")


class BoardGap(CuratedModel):
    """One item the board did not print, and the rule that refused it."""

    item_id: str = Field(min_length=1)
    why: Literal["no_picture", "upscale", "no_room"]


class BoardPlan(CuratedModel):
    """One page's board: its cells, its refusals, the material that continues, and every reason."""

    cells: tuple[BoardCell, ...] = ()
    bands: tuple[BoardBand, ...] = ()
    gaps: tuple[BoardGap, ...] = ()
    rest: tuple[str, ...] = Field(
        default=(),
        description="The items that continue on the next page, in their own order. Never cut.",
    )
    reasons: tuple[Reason, ...] = ()
    bottom_px: Px = Field(
        default=0, description="The deepest cell's foot, so a caller can state the page's air."
    )
    cost: float = Field(
        default=0.0, description="What this page's filling paid, summed over its bands."
    )

    @model_validator(mode="after")
    def _every_item_is_accounted_for_once(self) -> BoardPlan:
        """One item is in one place: printed, refused, or on its way to the next page."""
        printed = [cell.item_id for cell in self.cells] + [gap.item_id for gap in self.gaps]
        if len(printed) != len(set(printed)):
            raise ValueError("an item is placed or refused twice on one page")
        if set(printed) & set(self.rest):
            raise ValueError("an item that printed or was refused cannot also continue")
        return self
