"""The crop law: the box a plate draws, and whether it may follow the picture's subject.

Today a plate's crop follows the picture's focus and hopes. FX3 measured what that costs: at a 3:2
plate 47 % of the four nights' pictures lose their subject, and the sheet of 26 real pictures
(`harness-local/agent-workflow/evidence/crops/sc1/`) shows the three ways it happens — a burned-in
title cut to "PRISE UKRAINE VI", a logotype cut to "pv", a product's temple arm cut off. This module
is the one law that answers it, and `facts.pictures.safe_crop` is its box.

**What the crop keeps.** The largest box of the plate's aspect inside the frame, slid — one free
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
and `fit` is the outcome a renderer reads; ADR-0116's shot list builds on both rather than guessing.

    crop = crop_of(picture, 4 / 5)      # box, basis, fit
    safe_crop(picture, 4 / 5)           # the box alone, for a caller that draws its own fit
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.curated.contracts.blocks import Picture
from app.curated.contracts.common import Reason
from app.curated.contracts.picture_crop_rules import PictureCropRules, Trust, Why
from app.curated.contracts.picture_crop_rules import mattering as mattering
from app.curated.contracts.picture_crop_rules import subject_trust as subject_trust
from app.curated.contracts.picture_facts import PictureSubject, of

Box = tuple[float, float, float, float]

#: How the box is filled: `cover` crops the picture to the box, `whole` fits it inside
#: (letterboxed on the paper).
Fit = Literal["cover", "whole"]

#: The subject's kept share is bucketed before it is compared, so two placements that keep it to
#: the same percent are a tie and the words break it: the order is a ranking, not a sum of weights
#: (a sum let a chart's caption outbid the chart's own title).
_KEPT_BUCKETS = 100


@dataclass(frozen=True)
class Crop:
    """The box a plate draws, the fact that chose it, and how the pixels fill it.

    `box` is in frame shares (`(x0, y0, x1, y1)`), the same coordinates `safe_crop` always stated.
    `reason.params` carries `kept` (the share of the subject's box the crop keeps), `words` (how
    many mattering lettering boxes it had to place) and `aspect`, so a page can state why it cut
    what it cut. `fit="whole"` is the one outcome where the box is the whole frame: the plate
    letterboxes it.
    """

    box: Box
    reason: Reason
    fit: Fit


def kept_share(box: Box, crop: Box) -> float:
    """The share of a box's own area that survives a crop, from 0 (gone) to 1 (whole).

    Both boxes are fractions of the same frame: `(x0, y0, x1, y1)`. A box the crop does not
    touch keeps 1.0; a box entirely outside it keeps 0.0. The area is the measure, not the
    width: a crop that keeps the middle of a figure and cuts its head has kept most of it.
    """
    width = max(0.0, min(box[2], crop[2]) - max(box[0], crop[0]))
    height = max(0.0, min(box[3], crop[3]) - max(box[1], crop[1]))
    area = (box[2] - box[0]) * (box[3] - box[1])
    if area <= 0:
        return 1.0
    return round(width * height / area, 4)


def crop_of(
    picture: Picture, aspect: float, *, rules: PictureCropRules | None = None
) -> Crop:
    """The box of `aspect` (width over height) a plate draws, with the fact that chose it.

    `aspect` is the box the plate fills. The answer is the same whatever the file's size: every
    box is in shares of the frame.
    """
    chosen = rules or PictureCropRules()
    capacity = of(picture).capacity
    frame_aspect = (capacity.px_w or 1) / (capacity.px_h or 1)
    if aspect <= 0 or frame_aspect <= 0:
        reason = _reason("crop.fit_whole", why="aspect", aspect=aspect)
        return Crop((0.0, 0.0, 1.0, 1.0), reason, "whole")
    trust = subject_trust(picture, chosen)
    subject = capacity.subject
    words = mattering(picture, chosen)
    size = _window(frame_aspect, aspect)
    anchor = _anchor(trust, subject, capacity.focus)
    if not trust.trusted and words and not _holds(_union(words), size):
        # No placement of this aspect keeps the words: print the picture whole, never half a title.
        why = trust.why if trust.why is not None else "no_subject"
        return Crop(
            (0.0, 0.0, 1.0, 1.0), _reason("crop.fit_whole", why=why, aspect=aspect), "whole"
        )
    trusted_box = subject.box if trust.trusted and subject is not None else None
    best = max(
        _candidates(size, anchor, trusted_box, words),
        key=lambda start: _score(start, size, anchor, trust, subject, words),
    )
    box = _place(best, size)
    code = "crop.subject" if trust.trusted else "crop.subject_untrusted"
    params: dict[str, float | int | str] = {
        "aspect": round(aspect, 3),
        "words": len(words),
        "words_kept": round(_words_kept(words, box), 3),
    }
    if trust.trusted:
        params["kept"] = kept_share(subject.box, box) if subject is not None else 0.0
    else:
        # A share of a subject the law does not trust is not a claim anyone may read.
        params["why"] = str(trust.why)
    return Crop(box, _reason(code, **params), "cover")


def safe_crop(picture: Picture, aspect: float) -> Box:
    """The box of this aspect a plate draws: `crop_of`'s box, for a caller that owns its fit."""
    return crop_of(picture, aspect).box


# --- the geometry --------------------------------------------------------------------------


def _window(frame_aspect: float, aspect: float) -> tuple[float, float]:
    """The largest box of `aspect` inside the frame, as shares: `(width, height)`."""
    if aspect >= frame_aspect:
        return (1.0, frame_aspect / aspect)
    return (aspect / frame_aspect, 1.0)


def _place(start: float, size: tuple[float, float]) -> Box:
    """A box of `size` whose free coordinate starts at `start`, slid inside the frame."""
    width, height = size
    if height < 1.0:
        low = _edge(start, height)
        return (0.0, low, 1.0, low + height)
    low = _edge(start, width)
    return (low, 0.0, low + width, 1.0)


def _edge(start: float, size: float) -> float:
    """A box's start, slid inside the frame rather than through its edge."""
    return min(max(0.0, start), max(0.0, 1.0 - size))


def _candidates(
    size: tuple[float, float], anchor: tuple[float, float], subject: Box | None, words: list[Box]
) -> list[float]:
    """Every start worth scoring on the one free coordinate: the edges, the anchor, each box."""
    width, height = size
    along = 1 if height < 1.0 else 0
    span = height if height < 1.0 else width
    starts = [0.0, 1.0 - span, anchor[along] - span / 2]
    for box in ([subject] if subject is not None else []) + words:
        starts.append(box[along])
        starts.append(box[along + 2] - span)
    return starts


def _score(
    start: float,
    size: tuple[float, float],
    anchor: tuple[float, float],
    trust: Trust,
    subject: PictureSubject | None,
    words: list[Box],
) -> tuple[int, int, int, float]:
    """A placement's rank, in the law's own order of decision.

    1. the share of a trusted subject it keeps (bucketed, so a tenth of a percent is a tie);
    2. whether it keeps the mattering words whole;
    3. the share of those words it keeps;
    4. how near its centre sits to the anchor — the last tie-break, so two equal placements resolve
       the same way on every run.
    """
    box = _place(start, size)
    along = 1 if size[1] < 1.0 else 0
    centre = (box[along] + box[along + 2]) / 2
    kept = (
        round(kept_share(subject.box, box) * _KEPT_BUCKETS)
        if trust.trusted and subject is not None
        else 0
    )
    whole = 1 if words and all(_inside(one, box) for one in words) else 0
    kept_words = round(_words_kept(words, box) * _KEPT_BUCKETS) if words else 0
    return (kept, whole, kept_words, -abs(centre - anchor[along]))


def _anchor(
    trust: Trust, subject: PictureSubject | None, focus: tuple[float, float] | None
) -> tuple[float, float]:
    """The crop's centre: the subject's middle when trusted, else the frame's centre of detail."""
    if trust.trusted and subject is not None:
        box = subject.box
        return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
    return focus if focus is not None else (0.5, 0.5)


# --- the lettering -------------------------------------------------------------------------


def _words_kept(words: list[Box], box: Box) -> float:
    """The share of the mattering lettering's area a crop keeps."""
    total = sum(_area(one) for one in words)
    if total <= 0:
        return 1.0
    return sum(_area(one) * kept_share(one, box) for one in words) / total


def _union(boxes: list[Box]) -> Box:
    """The envelope of a set of boxes: every one of them whole is this one whole."""
    return (
        min(box[0] for box in boxes),
        min(box[1] for box in boxes),
        max(box[2] for box in boxes),
        max(box[3] for box in boxes),
    )


def _holds(box: Box, size: tuple[float, float]) -> bool:
    """Whether a box of `size` can contain this box whole, at some placement."""
    width, height = size
    return (box[2] - box[0]) <= width + 1e-9 and (box[3] - box[1]) <= height + 1e-9


def _inside(box: Box, crop: Box) -> bool:
    return (
        box[0] >= crop[0] - 1e-9
        and box[1] >= crop[1] - 1e-9
        and box[2] <= crop[2] + 1e-9
        and box[3] <= crop[3] + 1e-9
    )


def _area(box: Box) -> float:
    return max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])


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
