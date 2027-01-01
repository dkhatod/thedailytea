"""The plan's native face: a Mincho subset cut to one edition's printed native titles."""

from __future__ import annotations

from typing import Annotated, Self

from pydantic import Field, model_validator

from .common import CuratedModel


class NativeFace(CuratedModel):
    """The Mincho cut to this frame's own native titles, carried in the plan.

    `docs/art-direction.md` §8: a Japanese title is set in one hand. The kana cut cannot
    draw a kanji, so at compose time the movement's Mincho is cut to exactly the glyphs of
    the edition's native titles (`app.curated.typeset.native_face`) and the plan carries
    the result. The plan carries the bytes because a font is part of what the reader draws
    and the browser talks only to SvelteKit: no route, no cache and no second request to
    keep in step with the composed plan.

    The face adds glyphs; it never replaces the movement's own cut. `base` is the cut it
    extends (one generation of the same file), so the reader stacks this face first and
    lets the base, then the style's fallback tail, draw everything else.
    """

    hash: str = Field(
        min_length=1,
        description=(
            "The glyph set's hash: the cache key, so two editions that print the same "
            "glyphs carry byte-identical faces under one name."
        ),
    )
    family: str = Field(min_length=1, description="The CSS family the reader declares.")
    base: str = Field(
        min_length=1,
        description="The shipped cut this face extends: its kana, its Latin, its design.",
    )
    glyphs: str = Field(
        min_length=1,
        description="The characters this face adds, in code-point order, as a string.",
    )
    bytes: Annotated[int, Field(ge=1)]
    woff2_b64: str = Field(
        min_length=1, description="The subset woff2, base64, as the plan carries it."
    )

    @model_validator(mode="after")
    def _the_family_names_the_glyph_set(self) -> Self:
        """One rule: the family is the hash's own name, so a face is content-addressed."""
        if self.family != f"curated-native-{self.hash}":
            raise ValueError("a native face's family is `curated-native-<hash>`")
        if self.glyphs != "".join(sorted(self.glyphs)):
            raise ValueError("a native face states its glyphs in code-point order")
        return self
