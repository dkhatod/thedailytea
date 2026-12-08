"""The fill ladder: the moves that close a short page, with the limits the style sets.

`style.py` is the top-level style contract; this module is its fit data
(page kit §7.5, §2.10): the five moves in the page kit's numbering, the slack
they may take, the edition-wide settings step 3 tries, and the penalty weights
step 2 reads.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import Field

from .common import CuratedModel, JsonScalar, Px

#: The five moves of page kit §7.5, in the page kit's own numbering (§2.10).
FitStep = Annotated[int, Field(ge=1, le=5)]


class FitMove(CuratedModel):
    """One move that closes a short page, with the limit the style sets for it."""

    step: FitStep
    code: str = Field(min_length=1)
    limit_px: Px | None = None
    params: dict[str, JsonScalar] = Field(default_factory=dict)


class Fit(CuratedModel):
    """The fill ladder as data: its moves, its slack, and its weights.

    Penalty weights are optional: step 2 is the first step that reads them
    (§2.10), and step 0 must not invent the numbers.
    """

    moves: list[FitMove] = Field(min_length=1)
    slack_max_px: Px
    scale_steps: list[float] = Field(
        default_factory=list,
        description="The edition-wide settings tried at step 3, e.g. [0, 0.5, -0.5, 1, -1].",
    )
    penalties: dict[str, int] | None = None
