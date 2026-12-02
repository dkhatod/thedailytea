"""Whether a crop may follow a picture's subject: one row of numbers and one reading of the facts.

A picture's subject is the crop's guide only while the subject is a figure. Four facts decide that,
and they are read from the picture record alone — so every layer may ask (`facts.picture_crop`'s
crop law, `flow/pick_and_crop`'s printed centre) and no two of them can disagree:

| why | the fact |
|---|---|
| `kind` | the source states a screenshot, or the address is an avatar/logotype/favicon |
| `no_subject` | the picture states no subject at all |
| `speck` | the subject's box is under `speck_share` of the frame: a sign, not a figure |
| `words` | mattering lettering covers `words_share` or more: the picture is its words |

**The numbers are measured, not tasted** (`evidence/crops/DESIGN.md` §2 and the 26-picture sheet
under `evidence/crops/sc1/`):

- `words_share` 0.10 — at 0.10 every falsifier row whose words a crop cut by eye is caught and no
  photograph is (18 % of the 5 182 stored pictures); at 0.25 the tweet, the 2011 tweet card, the
  title card and the spacewalk still print cut.
- `word_min_share` 0.02 — build 10's own floor for lettering that matters. The detector states *a*
  box on 56 % of pictures because its floor is 0.2 %, so a crop that kept every box would be pushed
  around a number plate on a wall.
- `speck_share` 0.04 — the corpus's 5th percentile of subject-box area is 0.039.

They are fields of this row, not literals in a code path: a caller that holds a different row passes
it, and a test states a row of its own. (The row lives here rather than in `styles/magazine/
rules.json` because the facts and flow layers may not read the style document — import-linter — and
this is where a contract they both read can state it.)

**The address is read, not guessed.** `kind` reads the source's stated kind (`screenshot`,
`avatar_or_logo`) and the address's own name (`is_avatar_or_logo`). The alt's words name a mark too,
and that reading lives in `facts.picture_kinds.role_of` for the page's *role*: the crop law reads
what the picture itself states.
"""

from __future__ import annotations

from typing import Literal, NamedTuple

from pydantic import Field

from .blocks import Picture
from .common import CuratedModel
from .picture_facts import is_avatar_or_logo, of

#: Why the crop may not follow the subject: the four facts that decide it.
type Why = Literal["kind", "no_subject", "speck", "words"]

#: The kinds the source states for a mark, which are never cut.
_MARK_KINDS = ("screenshot", "avatar_or_logo")


class PictureCropRules(CuratedModel):
    """The numbers the crop law trusts a subject by, and the measurement each came from."""

    words_share: float = Field(default=0.10, ge=0.0, le=1.0)
    word_min_share: float = Field(default=0.02, ge=0.0, le=1.0)
    speck_share: float = Field(default=0.04, ge=0.0, le=1.0)
    optical_share: float = Field(
        default=0.45,
        ge=0.0,
        le=1.0,
        description=(
            "Where a whole-fit picture hangs in its slot, 0 top to 1 bottom: a picture sits a "
            "little high on the wall, so the paper it leaves pools at its foot."
        ),
    )
    note: str | None = Field(
        default=(
            "Measured on 26 real pictures (evidence/crops/sc1/): mattering lettering over 10 % of "
            "the frame catches every row whose words a crop cut by eye and no photograph; 2 % is "
            "build 10's lettering floor; 4 % is the corpus's 5th percentile of subject-box area."
        ),
        description="The measurement these numbers came from.",
    )


class Trust(NamedTuple):
    """Whether the crop may follow the stated subject, and the fact that says not."""

    trusted: bool
    why: Why | None


def subject_trust(picture: Picture, rules: PictureCropRules | None = None) -> Trust:
    """Whether a crop may follow this picture's subject, and the fact that says not.

    One call for a page that wants to know whether a close shot may be invented at all (ADR-0116
    D5): an untrusted picture offers its whole frame, never an invented crop.
    """
    chosen = rules or PictureCropRules()
    if picture.kind in _MARK_KINDS or is_avatar_or_logo(picture.url):
        return Trust(False, "kind")
    subject = of(picture).capacity.subject
    if subject is None:
        return Trust(False, "no_subject")
    if _area(subject.box) < chosen.speck_share:
        return Trust(False, "speck")
    if words_share(picture, chosen) >= chosen.words_share:
        return Trust(False, "words")
    return Trust(True, None)


def mattering(picture: Picture, rules: PictureCropRules | None = None) -> list[tuple]:
    """The lettering boxes a crop must keep clear: `word_min_share` of the frame or more."""
    chosen = rules or PictureCropRules()
    return [box for box in of(picture).capacity.baked_text if _area(box) >= chosen.word_min_share]


def words_share(picture: Picture, rules: PictureCropRules | None = None) -> float:
    """The share of the frame the mattering lettering covers (its boxes do not overlap)."""
    return round(sum(_area(box) for box in mattering(picture, rules)), 4)


def fits_whole(picture: Picture, aspect: float, rules: PictureCropRules | None = None) -> bool:
    """Whether a picture prints whole inside a box of `aspect`: the one outcome a crop cannot serve.

    True when the subject is untrusted, the picture states mattering lettering, and no placement
    of the aspect's window inside the frame contains every mattering word box. A trusted subject
    that is simply too big is *not* whole-fit: a figure is cropped at the knees, a word is not cut.
    """
    chosen = rules or PictureCropRules()
    if subject_trust(picture, chosen).trusted:
        return False
    words = mattering(picture, chosen)
    if not words:
        return False
    capacity = of(picture).capacity
    frame = (capacity.px_w or 1) / (capacity.px_h or 1)
    if aspect <= 0 or frame <= 0:
        return True
    width, height = (1.0, frame / aspect) if aspect >= frame else (aspect / frame, 1.0)
    union = (
        min(box[0] for box in words),
        min(box[1] for box in words),
        max(box[2] for box in words),
        max(box[3] for box in words),
    )
    return (union[2] - union[0]) > width + 1e-9 or (union[3] - union[1]) > height + 1e-9


def _area(box: tuple) -> float:
    return max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])


__all__ = [
    "PictureCropRules",
    "Trust",
    "Why",
    "fits_whole",
    "mattering",
    "subject_trust",
    "words_share",
]
