"""The small records a plan's primitives and pages carry: lines, an end mark, a rendition.

Split out of `page_plan.py` when the drawing vocabulary (ADR-0122) pushed that module to its
size ceiling. The names are re-exported from `page_plan`, so every caller keeps its import and
the split is a move, not a rename.
"""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from .common import CuratedModel, Px, Tone, TypePx
from .picture_facts import Box as FrameBox


class TextLine(CuratedModel):
    """One line, already broken by the composer, with its measured width."""

    text: str
    width_px: Px
    indent_px: Px = Field(
        default=0,
        ge=0,
        description=(
            "How far this line starts past the primitive's left edge: a drop cap's first "
            "lines carry the cap's width here, so no glyph of the cap touches body ink "
            "(NR1d). A plan stored before the field existed indents nothing."
        ),
    )
    tail: str | None = Field(
        default=None,
        description=(
            "A row's trailing stated value, drawn against the right edge of its measure: "
            "a duration the source states. None prints no tail."
        ),
    )
    tail_w_px: Px = Field(
        default=0,
        ge=0,
        description="The measured width of `tail`, reserved from the row's title lines.",
    )


class EndMark(CuratedModel):
    """One story's end mark, as the style states it (owner, D138/D162).

    A printer's tombstone is a box of ink after the last word, never a character, so no face is
    asked for a glyph it does not ship. The look is data: the style's shape row states the size
    (from the face's cap height), the ink, the shape and the air after it.
    """

    size_px: TypePx = Field(gt=0, description="The box's side, from the style's cap height.")
    gap_px: Px = Field(default=8, ge=0, description="The air after the last word.")
    shape: Literal["square", "circle", "diamond"] = "square"
    tone: Tone = "accent"


class PictureRendition(CuratedModel):
    """The size of the file a page prints, and the box it was chosen for (ADR-0116 amendment 01).

    The plan's own statement, next to `src`: a critic reads what the page spent without
    measuring the source, and the box is the one the choice was made for, which a later
    layout change does not rewrite.

    An edition-bound picture adds the rendition identity its stored bytes are served by: the
    stored digest, the source content digest, the recompression transform and the stored
    pixels. `state` says whether this edition kept the readable rendition or states it missing;
    None keeps a plan stored before edition custody drawing exactly as it did.
    """

    w_px: Px
    h_px: Px
    box_px: tuple[Px, Px] = Field(
        description="The printed box's `(w, h)` in page pixels: the size the file had to hold."
    )
    content_box: FrameBox | None = Field(
        default=None,
        description=(
            "The picture's own box inside the file, `(x0, y0, x1, y1)` as shares, when the "
            "chosen form carries bars."
        ),
    )
    state: Literal["stored", "missing"] | None = None
    digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    source_digest: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    transform: Literal["rendition-v1"] | None = None
    media_type: Literal["image/webp"] | None = None
    stored_px: tuple[Px, Px] | None = None

    @model_validator(mode="after")
    def _edition_identity_matches_its_state(self) -> Self:
        if self.state is None:
            return self
        if self.state == "stored":
            if (
                self.digest is None
                or self.source_digest is None
                or self.transform != "rendition-v1"
                or self.media_type != "image/webp"
                or self.stored_px is None
            ):
                raise ValueError(
                    "a stored rendition states its digest, source, transform and pixels"
                )
            return self
        if any(
            value is not None
            for value in (self.digest, self.transform, self.media_type, self.stored_px)
        ):
            raise ValueError("a missing rendition carries no stored digest or pixels")
        return self


__all__ = ["EndMark", "PictureRendition", "TextLine"]
