"""Pages: the order, the front's cast, the contents, the end panel, and the reader's options.

`style.py` is the top-level style contract; this module is its page-order data
(page kit §7.6, ADR-0088 amendment 27): when an edition gets a contents page,
what the front's cast may hold, the forms the end panel may take, the reader's
length shapes, and the options a style offers.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field

from .common import CuratedModel, JsonScalar, Px
from .edition_shape import EditionShape


class Contents(CuratedModel):
    """When the edition gets a contents page, and what it prints."""

    min_features: int = Field(ge=1, description="A shorter edition has no contents page.")


class CoverRules(CuratedModel):
    """The front's cast, as style data (ADR-0088 amendment 27).

    `lead_desks` names the desks whose items may occupy the cover's printed cast. The
    editor still authors `plan.lead`; a refused desk produces a structured reason, never a
    second lead. `cast_rows` caps the other lines. `cast_picture_ratio` and
    `cast_picture_min_px` say when one cast story may carry its own picture and how small it
    must be drawn beside its headline.
    """

    lead_desks: tuple[str, ...]
    """The desks whose items may stand on the front: style data only, no code default
    (`news`, `long_reads`, `watching` in code was a section list in the wrong layer)."""
    cast_rows: int = Field(default=4, ge=1, le=4)
    cast_picture: bool = True
    cast_picture_ratio: float = Field(default=0.42, gt=0.0, lt=1.0)
    cast_picture_min_px: int = Field(default=900, ge=1)
    headline_scale_min: int = Field(default=8, ge=2)
    credit_from: Literal["creator", "source_name", "outlet"] = "creator"
    cast_max_lines: int = Field(default=2, ge=1)
    cast_max_lines_phone: int = Field(default=4, ge=1)
    headline_max_lines: int = Field(default=3, ge=1)


class EndPanel(CuratedModel):
    """The forms the end panel may take, and the room each needs (page kit §7.6)."""

    forms: list[Annotated[str, Field(pattern=r"^(band|stack|back)$")]] = Field(min_length=1)
    min_band_px: Px | None = None
    min_stack_px: Px | None = None
    min_back_px: Px | None = None
    own_page_form: Annotated[str, Field(pattern=r"^(band|stack|back)$")] = "back"


class Pages(CuratedModel):
    """The page order, and the rules for the pages that are not sections."""

    order: list[str] = Field(min_length=1)
    contents: Contents
    end: EndPanel
    #: One entry per reader length (`short`, `medium`, `long`), plus the default. The composer
    #: reads the reader's `preset.time`; a style that names no shape keeps the house default.
    shapes: dict[str, EditionShape] = Field(default_factory=dict)
    default_shape: str = Field(default="usual")

    def shape(self, depth: str = "") -> EditionShape:
        """The edition shape for the reader's time, the default when it names none.

        `short` is the reader's "Morning tea" sitting, `long` the weekend one. A style that states
        one entry under `usual` serves every length until a second entry is written.
        """
        if depth and depth in self.shapes:
            return self.shapes[depth]
        if self.default_shape in self.shapes:
            return self.shapes[self.default_shape]
        return EditionShape() if not self.shapes else next(iter(self.shapes.values()))


class StyleOption(CuratedModel):
    """A choice a style offers the reader, with its values, default and one sentence."""

    option_id: str = Field(min_length=1)
    default: JsonScalar
    sentence: str = Field(min_length=1)
    values: list[JsonScalar] = Field(default_factory=list)
