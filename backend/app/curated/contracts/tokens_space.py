"""The token sheet's rule tones and spacing scale, with their own limits.

Split from `tokens.py` so each part keeps its budget; `tokens.py` re-exports both names.
"""

from __future__ import annotations

from pydantic import Field, model_validator

from .common import CuratedModel
from .tokens_error import TokenError


class RuleTones(CuratedModel):
    """The three rule tones as a share of the page's own type: hair, mid, head."""

    hair: float = Field(gt=0, lt=1)
    mid: float = Field(gt=0, lt=1)
    head: float = Field(gt=0, lt=1)

    @model_validator(mode="after")
    def _the_hierarchy_is_a_hierarchy(self) -> RuleTones:
        if not self.hair < self.mid < self.head:
            raise TokenError("rule tones must open upward: hair < mid < head")
        return self

    def shares(self) -> dict[str, float]:
        """The tones as a plain mapping, for the style's `tokens.rule`."""
        return {"hair": self.hair, "mid": self.mid, "head": self.head}


class Space(CuratedModel):
    """The spacing scale, the two floors, and the reading measure: one owner each."""

    scale_px: list[float] = Field(min_length=1)
    # why: one named owner for the 520 block width and wide-frame floor · C1 section owner dedupe
    block_px: float = Field(default=520, gt=0)
    read_floor_px: float = Field(gt=0)
    furniture_floor_px: float = Field(gt=0)
    cap_height_px: float = Field(gt=0)
    #: The characters per line a body column reads comfortably (the critic's
    #: `critic.measure_off` reading, stated never charged). One range per style, because a
    #: narrow news column and a wide page do not read the same.
    measure_floor_chars: int = Field(default=28, gt=0)
    measure_ceil_chars: int = Field(default=72, gt=0)

    @model_validator(mode="after")
    def _measure_opens_upward(self) -> Space:
        if self.measure_floor_chars >= self.measure_ceil_chars:
            raise TokenError("measure_floor_chars must be less than measure_ceil_chars")
        return self
