"""The block language: the primitives a style writes, and the rules they obey.

The procedure is shared code; the blocks and their numbers are style data
(implementation plan §2.4). This module owns that vocabulary alone, so a look
can be added without widening the style contract or the page plan.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal, Self

from pydantic import Field, model_validator

from .common import CuratedModel, Px, Tone
from .form_route import FactPath
from .picture_scale import PictureFit, PictureRole, PictureTreatment

#: The facts of an item a block may need (page kit §5, "Needs").
FactSlot = Literal[
    "title",
    "creator",
    "deck",
    "when",
    "length",
    "series",
    "episode",
    "of",
    "picture",
    "body",
    "tracks",
    "url",
    "lead_colour",
]

#: The primitives a block is built from (plan §3). `layer` overlays one mass on a
#: picture; `flow` is the furniture's run of inline parts.
PrimitiveType = Literal[
    "stack", "row", "flow", "text", "line", "picture", "rule", "marks", "rows", "layer"
]

#: The closed set of composition effects. A new look states these values; it does
#: not add an effect code or a page primitive.
EffectCode = Literal["field.from_palette", "scrim", "numeral.clip", "bleed"]

#: Where a layer's child stack stands: the measured quiet region, the whole
#: picture frame, or the paper when the picture states no usable region.
Anchor = Literal["picture.quiet", "picture.frame"] | None

Align = Literal["start", "center", "end"]


class Glue(CuratedModel):
    """Space or material that may stretch between limits, with a priority."""

    min_px: Px
    ideal_px: Px
    max_px: Px
    priority: int = Field(default=1, ge=1)

    @model_validator(mode="after")
    def _limits_are_ordered(self) -> Self:
        if not self.min_px <= self.ideal_px <= self.max_px:
            raise ValueError("glue needs min_px <= ideal_px <= max_px")
        return self


class Primitive(CuratedModel):
    """One part of a block. A tree, so a block composes its parts without code."""

    type: PrimitiveType
    style: str | None = Field(default=None, description="A type role, or a named style.")
    text: str | None = Field(default=None, description="A label, or `{field}` to fill.")
    glue: Glue | None = None
    min_px: Px | None = Field(default=None, description="A picture slot's smallest width.")
    ideal_px: Px | None = None
    max_px: Px | None = None
    crop: float | None = Field(default=None, ge=0, le=1)
    tone: Tone | None = Field(
        default=None, description="The palette slot this part draws in; a role's default otherwise."
    )
    shares: list[Px | Literal["fit"]] | None = Field(
        default=None,
        description=(
            "A row's or flow's width for each child, in px. A zero takes a share of what is "
            "left after the others and the gaps, which is how a `1fr` column is written; "
            "`fit` is the child's own natural width (a picture's slot, a marks row's marks)."
        ),
    )
    gap_px: Px | None = Field(
        default=None, description="The space between two children of a row or a flow."
    )
    align: Literal["left", "right"] = Field(
        default="left",
        description=(
            "Which edge of its box a text part stands against (§7.1). `right` is the mockup's "
            "right-hand column: a rundown row's length, a group's count."
        ),
    )
    row_gap_px: Px | None = Field(
        default=None, description="The space between two lines of a flow that wrapped."
    )
    scale_step: float | None = Field(
        default=None,
        description=(
            "How far a picture moves per edition scale step (§7.5 step 3). None takes the "
            "style's own step, so a picture in a head follows the edition; 0 is a picture "
            "that does not move, which is what a picture the size of its column is."
        ),
    )
    picture_role: PictureRole = "detail"
    """Read as a photograph (`detail`) or as architecture (`ground`), §15 rule 6."""
    picture_fit: PictureFit = "cover"
    """`cover`, `width` or `height`: the mode the plan's scale fact names."""
    picture_treatment: PictureTreatment = "none"
    """The named permission for a ground to claim more than native pixels."""
    #: The typed fact this part reads: a picture's source, or a text's bound value.
    source: FactPath | None = None
    #: Where a layer's stack stands over its picture. A leaf states no anchor.
    anchor: Anchor = None
    align_anchor: Align = Field(
        default="center", description="Where the layer's stack stands inside its anchor box."
    )
    #: The one mass this layer owns, so two franchises cannot share a layer.
    group: str | None = None
    #: The closed effect set, compiled onto existing plan fields by flow.
    effects: tuple[EffectCode, ...] = ()
    #: Which edges a `bleed` claims. A field claims the left edge and the frame's
    #: width; a poster claims the top and left edges at its own honest size.
    bleed_to: tuple[Literal["top", "left", "right", "width"], ...] = ("left", "width")
    #: Which half of a diptych this layer owns. A single-page block states none.
    slot: Literal["left", "right"] | None = None
    children: list[Primitive] = Field(default_factory=list)

    @model_validator(mode="after")
    def _leaf_or_branch(self) -> Self:
        """One rule: a primitive arranges children, or draws something."""
        arranges = self.type in ("stack", "row", "flow", "layer")
        if arranges and not self.children:
            raise ValueError(f"a {self.type} primitive needs children")
        if not arranges and self.children:
            raise ValueError(f"a {self.type} primitive cannot have children")
        if self.shares is not None:
            if self.type not in ("row", "flow"):
                raise ValueError(f"a {self.type} primitive takes no shares")
            if len(self.shares) != len(self.children):
                raise ValueError(
                    f"shares names {len(self.shares)} widths for {len(self.children)} children"
                )
        if self.type != "layer" and self.anchor is not None:
            raise ValueError("only a layer can name a picture anchor")
        if self.type == "layer":
            self._validate_layer()
        return self

    def _validate_layer(self) -> Self:
        """One layer, one picture mass: two pictures or two sources are refused."""

        def walk(primitives: Sequence[Primitive]) -> tuple[int, set[str | None]]:
            pictures = 0
            sources: set[str | None] = set()
            for primitive in primitives:
                if primitive.type == "layer":
                    raise ValueError("a layer cannot hold another layer")
                if primitive.type == "picture":
                    pictures += 1
                if primitive.source is not None:
                    sources.add(primitive.source)
                if primitive.children:
                    nested_pictures, nested_sources = walk(primitive.children)
                    pictures += nested_pictures
                    sources.update(nested_sources)
            return pictures, sources

        pictures, sources = walk(self.children)
        if pictures > 1:
            raise ValueError("a layer holds one picture mass, not two")
        if len(sources) > 1 or (self.source is not None and sources - {self.source}):
            raise ValueError("a layer holds one stated source")
        return self


class Block(CuratedModel):
    """A named block: what it needs, and its parts in reading order."""

    needs: list[FactSlot] = Field(default_factory=list)
    primitives: list[Primitive] = Field(min_length=1)


__all__ = [
    "Align",
    "Anchor",
    "Block",
    "EffectCode",
    "FactSlot",
    "Glue",
    "Primitive",
    "PrimitiveType",
]
