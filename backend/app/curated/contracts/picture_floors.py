"""The picture floors and the size ladder: style rows an art director can change as data.

Measured, not tasted. A kind's sharpness floor decides whether it may be a picture-led gesture; a
kind's veto refuses it as a lead at any sharpness; a rung decides the largest size a picture's own
pixels earn. The numbers and the measurement each one came from are in `styles/magazine/rules.json`;
this module is only their shape and the two lookups a consumer calls.
"""

from __future__ import annotations

from pydantic import Field

from .common import CuratedModel, Px


class PictureRung(CuratedModel):
    """One size a picture may take, and the pixels that earn it (art direction §5).

    The rungs are a ladder: a picture takes the highest rung its own long (and short) edge earns,
    and steps down when it does not. Nothing here guesses a measurement; a picture with no stated
    pixels takes the lowest rung.
    """

    rung: str = Field(min_length=1)
    long_edge_px: Px = Field(description="The smallest long edge that earns this rung.")
    short_edge_px: Px = Field(
        default=0, description="The smallest short edge; 0 means the long edge alone decides."
    )


class PictureFloor(CuratedModel):
    """The sharpness floor one kind of picture must reach to be a picture-led gesture.

    Measured, not tasted: a photograph at 0.80, a video still at 0.50 (stills compress to
    0.52-0.67), key art at 0.45, a title card at 0.35. `veto_as_lead` names a kind refused as a lead
    at any sharpness.
    """

    picture_kind: str = Field(min_length=1)
    min_sharpness: float | None = Field(default=None, ge=0.0, le=1.0)
    veto_as_lead: bool = Field(
        default=False, description="Refused as a lead whatever its sharpness (an avatar, a logo)."
    )
    note: str | None = Field(default=None, description="The measurement this number came from.")


class PictureFloors(CuratedModel):
    """The floors and the size ladder: style data, read by any gesture that sizes a picture."""

    kinds: list[PictureFloor] = Field(min_length=1)
    rungs: list[PictureRung] = Field(default_factory=list)

    def floor_for(self, kind: str | None) -> PictureFloor | None:
        """The row for a kind, or `None` when the style states none (a picture is not refused)."""
        return next((row for row in self.kinds if row.picture_kind == kind), None)

    def rung_for(self, long_edge: int, short_edge: int = 0) -> PictureRung | None:
        """The highest rung these pixels earn, or `None` when the picture earns no rung at all."""
        earned = [
            row
            for row in self.rungs
            if long_edge >= row.long_edge_px and short_edge >= row.short_edge_px
        ]
        return max(earned, key=lambda row: row.long_edge_px) if earned else None
