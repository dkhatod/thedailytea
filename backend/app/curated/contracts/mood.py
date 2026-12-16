"""The day's mood: three bounded parameters a shape may read, and the reason it states.

`docs/art-direction.md` §8: "The engine measures the day ... It sets a mood row for
saturation, density and how playful the moves may be. A grave news day goes quiet; a
premiere night gets louder. The mood is stated as a reason."

This module is the CONTRACT only (ORDER.md, C4). It states the row, its bounds and its
neutral value; nothing measures the day yet (Layer 4). Every shape that wants to read the
mood reads `style.mood` from day one, so a shape built before the measurement lands does
not need a rewrite:

- `saturation` — how much colour the ground may carry (0 grey, 1 full).
- `density` — how much a page may pack (0 air, 1 tight).
- `playfulness` — how far a move may stray from the plain grid (0 grave, 1 loud).

A parameter is a number between 0 and 1, never a word: a shape reads `mood.saturation` and
decides, and the number can be measured, tuned and compared. The neutral row is stated in
`styles/magazine/mood.json` and is also the default, so a style that states no mood row
still composes exactly as it does today.
"""

from __future__ import annotations

from pydantic import Field

from .common import CODE, CuratedModel, Reason

#: The neutral value of every parameter. Measured middle, so a shape that treats the mood as a
#: weight centres on the paper the engine prints today.
NEUTRAL_PARAMETER = 0.5

#: The reason a neutral day states. A style or a future measurement may state another code;
#: the sentence beside it is style data (`reason_text`), never this module's prose.
NEUTRAL_CODE = "mood.neutral"


class Mood(CuratedModel):
    """The day's tone, as three bounded numbers, and the reason the paper states for them."""

    saturation: float = Field(
        default=NEUTRAL_PARAMETER,
        ge=0,
        le=1,
        description="How much colour the ground may carry: 0 grey, 1 full.",
    )
    density: float = Field(
        default=NEUTRAL_PARAMETER,
        ge=0,
        le=1,
        description="How much a page may pack: 0 air, 1 tight.",
    )
    playfulness: float = Field(
        default=NEUTRAL_PARAMETER,
        ge=0,
        le=1,
        description="How far a move may stray from the plain grid: 0 grave, 1 loud.",
    )
    code: str = Field(
        default=NEUTRAL_CODE,
        pattern=CODE,
        description="The reason code the paper states for this row (`mood.neutral`).",
    )

    @property
    def is_neutral(self) -> bool:
        """Whether every parameter sits at its middle, so a shape may skip the row."""
        return (
            self.saturation == NEUTRAL_PARAMETER
            and self.density == NEUTRAL_PARAMETER
            and self.playfulness == NEUTRAL_PARAMETER
        )

    def reason(self) -> Reason:
        """The row as the reason the paper states: `{kind: mood, code, params}`.

        The three parameters ride in `params`, so a reader sees the numbers the day was set to
        and the sentence beside them stays in the style's own words.
        """
        return Reason(
            kind="mood",
            code=self.code,
            params={
                "saturation": self.saturation,
                "density": self.density,
                "playfulness": self.playfulness,
            },
        )


__all__ = ["NEUTRAL_CODE", "NEUTRAL_PARAMETER", "Mood"]
