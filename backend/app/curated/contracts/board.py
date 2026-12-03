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


class BoardRules(CuratedModel):
    """The board's numbers: one row a designer tunes, keyed in `forms.json` as `board`.

    Every default is the row the *mixed* proof page was drawn with, so a style that states
    nothing prints the same page (ADR-0134 §1.5).
    """

    column_shares: tuple[Annotated[float, Field(gt=0, le=1)], ...] = Field(
        default=(0.60, 0.40),
        description=(
            "Each column's share of the box's width, left to right. The first column is the "
            "widest and takes the lead. A board with three columns is this row, not a module."
        ),
    )
    gutter_px: Px = Field(default=16, description="The air between two columns, and inside a span.")
    block_gap_px: Px = Field(
        default=7, description="The air between a picture's foot and the first line of its words."
    )
    wide_aspect: Aspect = Field(
        default=1.9,
        description=(
            "At or above this, a picture is a strip: it may span every column, but only where the "
            "columns are level, so a span never overlaps a cell already placed."
        ),
    )
    balance_px: Px = Field(
        default=60,
        description=(
            "How far two columns' feet may differ before a span is refused. A span across uneven "
            "columns would run under a cell, so the board places a single column instead."
        ),
    )
    narrow_share: Annotated[float, Field(gt=0, le=1)] = Field(
        default=0.62,
        description=(
            "The narrower width a cell may take inside its column when the full width no longer "
            "fits the page's remaining height. A masonry board fills the gap instead of ending "
            "the page, and the notch it leaves is the board's own shape. Never below the "
            "picture's ceiling as well: a narrower cell is always allowed to be sharp."
        ),
    )
    min_cell_w: Px = Field(
        default=120, description="Narrower than this, a cell's words have no measure worth reading."
    )
    prefer: Literal["shortest", "widest"] = Field(
        default="shortest",
        description=(
            "Which column takes the next cell among those that fit: the one with the highest "
            "foot (a masonry board), or the widest one (a stack of shelves)."
        ),
    )
    span_all_min_cells: Annotated[int, Field(ge=0)] = Field(
        default=1,
        description=(
            "How many cells must already print before a strip may span the board. One keeps a "
            "single wide picture as the lead; more keeps the lead a cell and the strip the foot."
        ),
    )

    @model_validator(mode="after")
    def _shares_fill_the_box(self) -> BoardRules:
        total = sum(self.column_shares)
        if total > 1.0001:
            raise ValueError(
                "a board's column shares fill the box: their sum must not exceed 1, "
                f"got {total:.3f}"
            )
        if not self.column_shares:
            raise ValueError("a board states at least one column")
        return self


class BoardCell(CuratedModel):
    """One placed cell: the picture's box, the words' height, and where they both sit."""

    item_id: str = Field(min_length=1)
    x: Px
    y: Px
    w: Px = Field(gt=0)
    h_px: Px = Field(gt=0, description="The picture's box height, from the picture's own aspect.")
    block_h: Px = Field(ge=0, description="The words under the picture.")
    column: Annotated[int, Field(ge=0)]
    span: Annotated[int, Field(ge=1)]

    @property
    def bottom(self) -> int:
        """The foot of the whole cell: the picture, the gap, and its words."""
        return self.y + self.h_px + self.block_h


class BoardGap(CuratedModel):
    """One item the board did not print, and the rule that refused it."""

    item_id: str = Field(min_length=1)
    why: Literal["no_picture", "upscale", "no_room"]


class BoardPlan(CuratedModel):
    """One page's board: its cells, its refusals, the material that continues, and every reason."""

    cells: tuple[BoardCell, ...] = ()
    gaps: tuple[BoardGap, ...] = ()
    rest: tuple[str, ...] = Field(
        default=(),
        description="The items that continue on the next page, in their own order. Never cut.",
    )
    reasons: tuple[Reason, ...] = ()
    bottom_px: Px = Field(
        default=0, description="The deepest cell's foot, so a caller can state the page's air."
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
