"""The art judge's limits, as a style row: the numbers `docs/art-direction.md` states.

The law names the checks and, for several of them, the number: a page is never more than
25 % empty (`curated-edition-design.md` §13), one dominant per spread is 1.8 times the next
piece (art-direction §6), a title reaches 4.5 to 1 and display type 3 to 1 (§2), the numeral
is rationed to one per spread (§3), one native title per page (§8). Those are style values,
not code: the paper's art director changes them by editing `art.json`.

The row also states each rule's **severity** (`error`, `warn`, `info`). A judge that reports
before it refuses needs to say how loudly: ORDER.md Layer 2 asks J1 to report, and the set
that makes a finding a refusal flips one word here. A rule absent from `severity` is `warn`.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from .common import CuratedModel

#: How loudly a finding is stated. `error` is a defect the art director would not publish.
#: Nothing refuses composition yet: the severity is what a later ruling promotes.
Severity = Literal["error", "warn", "info"]

#: The severity a rule states when `art.json` does not name it.
DEFAULT_SEVERITY: Severity = "warn"

#: The contrast floors of WCAG 1.4.3, as art-direction §2 states them for this paper.
TEXT_FLOOR = 4.5
DISPLAY_FLOOR = 3.0
DISPLAY_PX = 24.0


class ArtRules(CuratedModel):
    """The art judge's limits. Every number here is one a designer would change."""

    #: §2, "Type on art is always readable": body type and the floor a display size takes.
    text_floor: float = Field(default=TEXT_FLOOR, gt=1.0, le=21.0)
    display_floor: float = Field(default=DISPLAY_FLOOR, gt=1.0, le=21.0)
    display_px: float = Field(default=DISPLAY_PX, gt=0.0)

    #: §1, "Tolerance: zero": the furniture stands in the same place on every page. Two
    #: pixels is a browser's rounding, the same tolerance the critic's box rules use.
    ghost_tolerance_px: int = Field(default=2, ge=0, le=24)

    #: §6 and design §13, "a page other than the paper's last is never more than 25 % empty":
    #: the share of the content box one empty rectangle may take before it is waste, and the
    #: smallest void (in px²) that counts at all — a margin is not a page.
    air_share: float = Field(default=0.25, gt=0.0, le=1.0)
    air_min_px: int = Field(default=40_000, ge=0)

    #: §6, "One dominant per spread": how much larger the entry must be than the next piece,
    #: and the share of the body box at which one piece is a dominant on its own.
    dominance: float = Field(default=1.8, gt=1.0)
    dominance_fill: float = Field(default=0.6, gt=0.0, le=1.0)

    #: ADR-0113 §2 / D161: the chroma a picture's own swatch must clear before it may lend a
    #: page its colour. Style data, not code, so taste can move it without a release. The
    #: decode states its own floor when it writes `vivid`; this one decides what *votes*.
    accent_chroma_floor: float = Field(default=0.10, ge=0.0, le=0.5)

    #: The share of the frame a swatch must hold to vote: the vote's own size floor, style data
    #: like the chroma floor above (D179: the vote size is a parameter).
    accent_min_share: float = Field(default=0.015, ge=0.0, le=1.0)

    #: The contrast the chosen ink's printed tone must hold on the page's own ground before the
    #: page may take it (ADR-0121: the page asks). Style data, like the floor above.
    accent_min_contrast: float = Field(default=4.5, gt=1.0, le=21.0)

    #: §9 "type in depth" and ADR-0122's stated stack: the share of a title's box a figure
    #: drawn above it may cover before the words are a texture rather than a title (D217).
    title_cover_share: float = Field(default=0.12, ge=0.0, le=1.0)

    #: §3, "at most one per spread": the numeral-as-image is a signature, not a pattern.
    numeral_per_spread: int = Field(default=1, ge=0)

    #: §8, "One native title per page": the vertical Japanese title is a signature too.
    native_titles_per_page: int = Field(default=1, ge=0)

    #: §5, "Nothing hides the subject": the share of a measured subject a type or numeral box
    #: may cover before it hides it, and the share of the subject a still's crop may cut.
    subject_cover_share: float = Field(default=0.02, ge=0.0, le=1.0)
    stills_cut_share: float = Field(default=0.02, ge=0.0, le=1.0)

    #: How loudly each rule speaks, by rule key. A rule it does not name is `warn`.
    severity: dict[str, Severity] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _floors_hold(self) -> ArtRules:
        """A display size may take a lower floor, never a higher one than the text."""
        if self.display_floor > self.text_floor:
            raise ValueError("a display floor above the text floor would refuse a title first")
        return self

    def severity_of(self, rule: str) -> Severity:
        """How loudly this rule speaks: its stated row, else `warn`."""
        return self.severity.get(rule, DEFAULT_SEVERITY)


__all__ = ["DEFAULT_SEVERITY", "DISPLAY_FLOOR", "DISPLAY_PX", "TEXT_FLOOR", "ArtRules", "Severity"]
