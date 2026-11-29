"""The body contract: the blocks a source wrote and the pictures in them.

An item's body is a list of blocks in the source's order (`BodyBlock`), and a
block may carry its own picture (`Picture`). Facts state what the page needs to
place a picture without decoding the file; ingest fills the measurements.

`ItemFacts` holds these; import the names from here when a module works on the
body itself (`docs/curated-edition-implementation-plan.md` §2.10, page kit §5a).
"""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from .breaks import divider_block_problem
from .common import BlockKind, CuratedModel, HexColour, Px
from .picture_shape import PictureShape

#: What a picture is, which decides how far it may stretch (page kit §5a)
PictureKind = Literal[
    "photograph",
    "key art",
    "video still",
    "sleeve",
    "screenshot",
    "illustration",
]

#: A shape as the source presents it: width to height, either side up to five
#: digits. A real crop reduces to `300:157`, so two digits was too few.
ASPECT = r"^\d{1,5}:\d{1,5}$"


class PicturePalette(CuratedModel):
    """Three tones measured from one picture's own pixels, not chosen by a form.

    `night` is the darkest saturated hue, `accent` the loudest usable hue and `ink` the
    lightest tone that clears the contrast floor against `night`. `chroma` is the frame's
    strongest saturation, so a near-monochrome source can be named as such.
    """

    night: HexColour
    accent: HexColour
    ink: HexColour
    chroma: float = Field(ge=0.0, le=1.0)


class Picture(CuratedModel):
    """A picture and the facts the engine needs to place it (page kit §5a).

    An item's lead picture states what it is and its shape. A body's inline image
    often states only a URL: 28 of 120 real ones had no size at all. The pixel size
    is optional too, because ingest fills it at step 3. The engine draws no picture
    beyond a size it cannot check.
    """

    kind: PictureKind | None = None
    aspect: str | None = Field(default=None, pattern=ASPECT)
    url: str | None = Field(default=None, min_length=1)
    px_w: Px | None = None
    px_h: Px | None = None
    colour: HexColour | None = Field(
        default=None, description="Computed from the picture at ingest, when a library exists."
    )
    palette: PicturePalette | None = Field(
        default=None,
        description="The picture's own measured night, accent and ink; absent until decoded.",
    )
    label: str | None = Field(default=None, description="The placeholder's own words.")
    credit: str | None = Field(
        default=None,
        description="The picture's stated credit. An alt or a caption never supplies one.",
    )
    missing: bool = Field(
        default=False,
        description=(
            "Whether ingest stated that the file could not be fetched or was refused. The "
            "page then prints no box at all: a frame that will never fill is worse than the "
            "space a photograph would have taken."
        ),
    )
    sharpness: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description=(
            "How much fine detail the file holds, from 0 to 1, measured from its pixels at "
            "ingest. Absent until something decodes the file: the facts builder reads blocks, "
            "never bytes, and it never guesses a measurement."
        ),
    )
    focus_x: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description=(
            "Where the picture's subject is across the frame, 0 to 1 from the left: the "
            "centroid of edge energy, measured at ingest. A crop that keeps this point keeps "
            "the subject."
        ),
    )
    focus_y: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Where the subject is down the frame, 0 to 1 from the top.",
    )
    contrast: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description=(
            "How far the picture's tones spread, from 0 to 1, measured from its pixels at "
            "ingest. Absent on the same rule as `sharpness`."
        ),
    )
    ink: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description=(
            "The share of the frame that is a near-extreme tone, from 0 to 1, measured at "
            "ingest. One of the three numbers the `whole` rule reads: lettering, a chart and "
            "cover art are ink on ground, a photograph is neither."
        ),
    )
    flat: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description=(
            "The share of the frame's 8x8 blocks that do not spread, from 0 to 1, measured at "
            "ingest: ground a photograph does not have."
        ),
    )
    edge: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description=(
            "The share of the frame that is a strong boundary, from 0 to 1, measured at "
            "ingest: the marks a drawing makes."
        ),
    )

    shape: PictureShape | None = Field(
        default=None,
        description=(
            "The picture's own shape, computed once in the facts layer from `px_w`/`px_h` and "
            "`ink`/`flat`/`edge` (`facts.pictures.shape`). A layout module reads it to choose "
            "a frame and never re-measures a pixel."
        ),
    )


class BodyBlock(CuratedModel):
    """One block of a source's body, in the source's order.

    A quote keeps its attribution. A heading keeps its level. A list keeps its
    items. A picture block keeps its own picture.
    """

    kind: BlockKind
    text: str = ""
    by: str | None = Field(default=None, description="A quote's attribution.")
    level: int | None = Field(default=None, ge=1, le=6)
    items: list[str] = Field(default_factory=list)
    picture: Picture | None = None
    words: int | None = Field(
        default=None,
        ge=0,
        description="The block's own word count, so a preview is priced from facts.",
    )
    divider_copies: int | None = Field(default=None, ge=1, description="Marks collapsed into one.")

    @model_validator(mode="after")
    def _holds_what_its_kind_needs(self) -> Self:
        """One rule: a block kind prints only with the fields that kind uses."""
        needs: dict[str, tuple[str, ...]] = {
            "paragraph": ("text",),
            "heading": ("text", "level"),
            "quote": ("text",),
            "list": ("items",),
            "image": ("picture",),
            "code": ("text",),
            "divider": (),
        }
        for name in needs[self.kind]:
            if getattr(self, name) in (None, "", []):
                raise ValueError(f"a {self.kind} block needs `{name}`")
        if problem := divider_block_problem(self):
            raise ValueError(problem)
        if self.kind != "heading" and self.level is not None:
            raise ValueError("only a heading block carries a level")
        if self.kind != "list" and self.items:
            raise ValueError(f"only a list block carries items, not a {self.kind}")
        if self.kind != "quote" and self.by is not None:
            raise ValueError("only a quote block carries an attribution")
        return self
