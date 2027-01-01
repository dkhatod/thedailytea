"""The style's resolved token values: colour, spacing, floors and the reading measure.

Split from `frame.py` so the frame geometry and the token values keep one owner each; the
`Tokens` name is re-exported there for every existing caller.
"""

from __future__ import annotations

from pydantic import Field

from .common import CuratedModel, HexColour, Px, TypePx
from .form_route import FormIds


class Tokens(CuratedModel):
    """Colour and space. Four spacing values and no others (page kit §7.1)."""

    colours: dict[str, HexColour] = Field(default_factory=dict)
    spacing_px: list[Px] = Field(min_length=1)
    block_px: Px = Field(
        default=520,
        gt=0,
        description="The one block width a rundown or desk pours in, and its wide-frame floor.",
    )
    floor_px: Px = Field(default=11, description="Nothing a reader reads is smaller.")
    furniture_floor_px: TypePx = Field(
        default=10.5,
        description=(
            "Nothing the paper uses to FIND a page is smaller: a label, a folio, a figure line "
            "is furniture, located rather than read (the 24 Nov ruling)."
        ),
    )
    rule: dict[str, float] = Field(
        default_factory=dict,
        description=(
            "The three rule tones as a share of the page's own type: hair, mid, head "
            "(`tokens.json` `rule`). Empty on a style stored before the tones were data."
        ),
    )
    cap_height_px: Px = Field(
        default=11,
        description=(
            "The body face's cap height: the size of a drawn printer's mark, which is a "
            "rule box rather than a glyph (owner ruling, 23 November)."
        ),
    )
    measure_floor_chars: int = Field(
        default=28,
        gt=0,
        description="The narrowest measure (characters per line) a body column reads at.",
    )
    measure_ceil_chars: int = Field(
        default=72,
        gt=0,
        description="The widest measure (characters per line) a body column reads at.",
    )
    #: The token sheet's form map, keyed by id. Values only; a token selects nothing.
    form: FormIds = Field(default_factory=lambda: FormIds(root={}))
