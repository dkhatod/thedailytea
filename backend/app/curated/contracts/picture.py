"""Pictures: how far a picture may move, and what a measured figure is worth.

`style.py` is the top-level style contract; this module is its picture data
(page kit §5a): the stretch a picture may take from its ideal size, the shape
an unstated picture of a kind gets, and the bonus a figure earns a page.
"""

from __future__ import annotations

from pydantic import Field

from .common import CuratedModel, Px

#: How far one edition scale step moves a picture, when the style does not say (§7.5 step 3).
DEFAULT_PICTURE_STEP = 0.25


class PictureStretch(CuratedModel):
    """How far a picture may move from its ideal size (page kit §5a)."""

    picture_kind: str = Field(min_length=1)
    aspect: str | None = Field(
        default=None,
        description="The shape a picture of this kind gets when its facts state none (§5a).",
    )
    shrink: float = Field(gt=0, le=1, description="The smallest share of its ideal size.")
    grow: float = Field(ge=1, description="The largest share of its ideal size.")
    max_width_px: Px | None = None
    column_fixed: bool = Field(
        default=False, description="A picture in a column is the column's width and does not move."
    )


#: The picture kind a style uses for a picture whose facts state no kind: the last word on a
#: picture nobody sized (page kit §5a).
UNSPECIFIED_PICTURE = "unspecified"


class FigureRules(CuratedModel):
    """What a measured figure is worth to a page, as two numbers a designer tunes.

    `band_bonus` is the air a band form may spend to print a figure instead of a rule and a
    head: the score is "least air", so the bonus is what makes a picture form win when the
    material can pop. `hold_px` is the matte a figure needs before it counts at all — the same
    number the style's `on_paper` row states, kept here so a band that cannot see the row's
    predicates still refuses a thumbnail.
    """

    band_bonus: float = Field(default=0.12, ge=0.0, le=1.0)
    hold_px: int = Field(default=400, ge=1)
    page_share: float = Field(
        default=0.45,
        ge=0.1,
        le=0.9,
        description=(
            "The most of its box a body picture may take. A picture that fills the page prints "
            "a head with no words under it (a reader's paper, 3 Dec 2026: page 3 printed one "
            "headline and air). The words always keep the rest."
        ),
    )
    pops_rundown: bool = Field(
        default=True,
        description=(
            "A figure prints beside its rundown row. The back list is the paper's longest dwell, "
            "so the best art there earns its space; a day with no figure prints the rows as they "
            "were, and a style that says no keeps every list plain."
        ),
    )
