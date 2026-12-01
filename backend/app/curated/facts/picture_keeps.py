"""What a plate's crop may not cut: the picture's own subject (ADR-0112 D3, BRIEF-FX3 §3).

The page cuts its art (art direction §9 and §10), and one law holds over every cut: nothing hides
the subject, nothing cuts a figure (`docs/art-direction.md` §5). Until the picture states where
its subject is, that law has no input; now it does (`of(picture).capacity.subject`, measured by
`core.subject_mask`). This module states the one question a plate asks before it prints a crop:

    does the crop I am about to draw keep the subject whole?

The crop is not invented here. `facts.pictures.safe_crop` is the page's one crop law — the
largest box of the frame's aspect, slid towards the picture's focus — so the fact is stated about
**that** box and no other. A plate that draws its own box can ask the same question with
`kept_share`.

**The tolerance is the measure's own, not a taste.** A subject box is stated to a thousandth of
the frame (`core.subject_mask` rounds every edge), and the mask behind it is 32 columns wide, so
a cut smaller than a cell is not a cut the measure can see. `KEPT_MIN` is 0.99 of the subject's
box area; the measured runs below state how many plates fall either side of it, so the tolerance
cannot be doing the work.

**A picture that states no subject states no reason.** 325 of the 5 232 stored pictures on the
four real nights state no subject (a flat frame, a speck, a file over the byte ceiling), and this
module answers `None` for them: "no subject measured" is not "the crop lost the subject".
"""

from __future__ import annotations

from app.curated.contracts.blocks import Picture
from app.curated.contracts.common import Reason
from app.curated.contracts.picture_facts import of

from .pictures import safe_crop

#: The share of the subject's box a crop must keep to state nothing. Inside the measure's own
#: rounding: a box edge is stated to 0.001 of the frame and the mask is 32 cells wide.
KEPT_MIN = 0.99

Box = tuple[float, float, float, float]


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


def subject_absent(picture: Picture, *, aspect: float) -> Reason | None:
    """The reason a plate of this aspect would cut the picture's subject, or `None`.

    `aspect` is the box the plate draws, width over height. The crop is `safe_crop`'s, the one
    the page draws, so a plate that prints through `safe_crop` can trust this answer; a plate
    with its own box calls `kept_share` with the subject's box.

    The code is ADR-0112's own (`plate.subject_absent`): the plate's frame does not show the
    subject it claims to. `kept` is the share that survives, so a plate that prints a figure's
    legs and no head states 0.6 and a plate that misses it entirely states 0.0.
    """
    capacity = of(picture).capacity
    subject = capacity.subject
    if subject is None:
        return None
    crop = safe_crop(picture, aspect)
    kept = kept_share(subject.box, crop)
    if kept >= KEPT_MIN:
        return None
    return Reason(
        kind="facts",
        code="plate.subject_absent",
        params={
            "kept": kept,
            "coverage": subject.coverage if subject.coverage is not None else 0.0,
            "aspect": round(aspect, 3),
        },
    )


__all__ = ["KEPT_MIN", "kept_share", "subject_absent"]
