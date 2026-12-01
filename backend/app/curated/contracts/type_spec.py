"""The type cell: one role's cut, size, leading, and the box its words stand in.

Split from `style.py` at the size ceiling. A display row states its own box (`box_pad_px`),
its fit ladder (`sizes`) and its line cap (`lines`), so a page shape's title steps down
instead of being cut; the paper's body roles state the line box alone.
"""

from __future__ import annotations

from typing import Self

from pydantic import Field, model_validator

from .common import TypePx
from .style_rows import InitialRow


class TypeSpec(InitialRow):
    """One type role: which cut, at which size, on which line, and how it is spaced.

    `caps` and `tracking_px` are the style's to state (plan §8.0, owner's decision of 17
    November): the cover's date labels and the folio print as tracked small caps because the
    block says so, not because the reader guesses from the role. Small caps here are capitals
    at the stated size — the face ships no small-cap variant — and `tracking_px` is the gap the
    renderer adds after each character. The schema stays minimal: another text property needs
    the owner's decision first.
    """

    cut: str = Field(min_length=1)
    size_px: TypePx
    line_px: TypePx
    caps: bool = Field(default=False, description="Set the words as capitals at `size_px`.")
    tracking_px: float | None = Field(
        default=None,
        description=(
            "The gap added after each character, in px. `None` is the face's own spacing; "
            "the composer measures every line with it, so a tracked label fits its column."
        ),
    )
    sizes: tuple[TypePx, ...] | None = Field(
        default=None,
        description=(
            "A display row's fit ladder: the composer tries each size and keeps the first "
            "whose words fit `lines` at the box's measure, so a long title steps down "
            "instead of being cut (r7's marquee title). `None` sets `size_px` alone."
        ),
    )
    lines: int | None = Field(
        default=None,
        ge=1,
        description="The most lines the box takes; with `sizes`, the ladder's fit test.",
    )
    box_pad_px: float | None = Field(
        default=None,
        description=(
            "The room this role's box keeps beyond its glyphs: the box is "
            "`size_px * lines + box_pad_px` instead of `line_px * lines`. `None` is the "
            "line box, which is what a body column wants; a display row that states its own "
            "box (a page shape's masthead or title) states this instead."
        ),
    )

    @model_validator(mode="after")
    def _tracking_is_tracking(self) -> Self:
        """Negative tracking closes the type up; wider than 5% of the type is a gap."""
        if self.tracking_px is None:
            return self
        if abs(self.tracking_px) > self.size_px + 1e-9:
            raise ValueError(
                f"tracking_px {self.tracking_px} is wider than the {self.size_px} px type"
            )
        return self
