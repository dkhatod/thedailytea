"""The crop law's reader: the box a plate draws, and whether it may follow the picture's subject.

Today a plate's crop follows the picture's focus and hopes. FX3 measured what that costs: at a 3:2
plate 47 % of the four nights' pictures lose their subject, and the sheet of 26 real pictures
(`harness-local/agent-workflow/evidence/crops/sc1/`) shows the three ways it happens — a burned-in
title cut to "PRISE UKRAINE VI", a logotype cut to "pv", a product's temple arm cut off.

The geometry is not this module's: `contracts/shots.crop_window` is the one window chooser every
crop path shares (ADR-0116, ADR-0121), and it was moved there whole. What stays here is the page's
own vocabulary:

**What the window keeps.** The largest box of the plate's aspect inside the frame, slid — one free
coordinate, at most a dozen candidate positions — to score best on, in order:

1. the picture's subject, whole, **when the subject can be trusted** (weight 3);
2. every *mattering* lettering box whole (weight 2), then the share of them kept (weight 1);
3. the anchor: the subject's middle when trusted, else the frame's centre of detail (the measured
   focus, else the frame's centre). Weight 0.5, so it only breaks a real tie.

**What makes a subject untrusted** (a fact, never a taste — `contracts/picture_crop_rules.py`
carries the numbers and where they were measured):

| why | the fact |
|---|---|
| `kind` | `picture_kinds.role_of` names a screenshot, an icon or a logo: a mark is never cut |
| `no_subject` | the picture states no subject at all |
| `speck` | the subject's box is under 4 % of the frame: a sign, not a figure |
| `words` | mattering lettering covers 10 % or more of the frame: the picture is its words |

An untrusted subject is not followed: the crop is placed on the lettering and the centre of detail
instead. When mattering lettering exists and **no** box of the aspect keeps it whole, the picture
**fits whole** (`fit="whole"`, code `crop.fit_whole`): the plate prints the frame letterboxed on the
paper instead of cutting a headline in half. A *trusted* subject that is simply taller or wider than
the box is a best-effort crop (`crop.subject`, with the share it kept in `params`) — a magazine cuts
a standing figure at the knees; it does not letterbox her.

**Mattering lettering** is a box of 2 % of the frame or more. The detector states a box on 56 % of
pictures because its own floor is 0.2 %, so a crop that kept every box would be pushed around a
number plate on a wall; build 10's measured floor is what separates words from scene lettering.

**The basis is data.** `reason.code` is what the box was chosen on (`crop.subject` = the subject,
`crop.subject_untrusted` = the lettering and the detail centre, `crop.fit_whole` = the whole frame),
`params["shot"]` names the shot the window belongs to (ADR-0116), and `fit` is the outcome a
renderer reads; ADR-0116's shot list builds on both rather than guessing.

    crop = crop_of(picture, 4 / 5)      # box, basis, fit
    safe_crop(picture, 4 / 5)           # the box alone, for a caller that draws its own fit
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.curated.contracts.blocks import Picture
from app.curated.contracts.common import Reason
from app.curated.contracts.picture_crop_rules import PictureCropRules, Trust, Why  # noqa: F401
from app.curated.contracts.picture_crop_rules import mattering as mattering
from app.curated.contracts.picture_crop_rules import subject_trust as subject_trust
from app.curated.contracts.shots import kept_share as kept_share
from app.curated.contracts.shots import crop_window

Box = tuple[float, float, float, float]

#: How the box is filled: `cover` crops the picture to the box, `whole` fits it inside
#: (letterboxed on the paper).
Fit = Literal["cover", "whole"]


@dataclass(frozen=True)
class Crop:
    """The box a plate draws, the fact that chose it, and how the pixels fill it.

    `box` is in frame shares (`(x0, y0, x1, y1)`), the same coordinates `safe_crop` always stated.
    `reason.params` carries `kept` (the share of the subject's box the crop keeps), `words` (how
    many mattering lettering boxes it had to place), `aspect` and the shot the window belongs to
    (ADR-0116), so a page can state why it cut what it cut. `fit="whole"` is the one outcome where
    the box is the whole frame: the plate letterboxes it.
    """

    box: Box
    reason: Reason
    fit: Fit


def crop_of(picture: Picture, aspect: float, *, rules: PictureCropRules | None = None) -> Crop:
    """The box of `aspect` (width over height) a plate draws, with the fact that chose it.

    `aspect` is the box the plate fills. The answer is the same whatever the file's size: every
    box is in shares of the frame. The window itself is `contracts.shots.crop_window`'s, so a plate
    and the page negotiation cannot disagree.
    """
    chosen = rules or PictureCropRules()
    window = crop_window(picture, aspect, chosen.shots)
    params: dict[str, float | int | str] = {
        "aspect": round(aspect, 3),
        "words": window.words,
        "words_kept": round(_words_kept(picture, window.box), 3),
        "shot": window.shot,
    }
    if window.fit == "whole":
        why = window.why if window.why is not None else "no_subject"
        return Crop(
            window.box,
            _reason("crop.fit_whole", why=why, **params),
            "whole",
        )
    if window.basis == "subject":
        params["kept"] = window.kept
        return Crop(window.box, _reason("crop.subject", **params), "cover")
    # A share of a subject the law does not trust is not a claim anyone may read.
    if window.why is not None:
        params["why"] = window.why
    return Crop(window.box, _reason("crop.subject_untrusted", **params), "cover")


def safe_crop(picture: Picture, aspect: float) -> Box:
    """The box of this aspect a plate draws: `crop_of`'s box, for a caller that owns its fit."""
    return crop_of(picture, aspect).box


def _words_kept(picture: Picture, box: Box) -> float:
    """The share of the mattering lettering's area a crop keeps, as the reason states it."""
    from app.curated.contracts.shots import words_kept

    return words_kept(mattering(picture), box)


def _reason(code: str, **params: float | int | str) -> Reason:
    """The structured reason the law states: `{kind, code, params}`, never prose."""
    return Reason(kind="facts", code=code, params=params)


__all__ = [
    "Box",
    "Crop",
    "Fit",
    "Trust",
    "Why",
    "crop_of",
    "kept_share",
    "mattering",
    "safe_crop",
    "subject_trust",
]
