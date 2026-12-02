"""The crop window a plate of a stated aspect draws: the one geometry every crop path shares.

A plate asks for a box of an aspect; the window that fills it is the largest one of that aspect
inside the picture's frame, slid — one free coordinate, a dozen candidates — to score best on, in
order: the trusted subject whole, every mattering lettering box whole, the share of those words
kept, and the distance from the anchor (the subject's middle when trusted, else the frame's
detail centre). `facts.picture_crop.crop_of` and `contracts.shots.ask` are its readers, so a block's
plate and a page's negotiation cannot disagree about which window is drawn.

It was `facts.picture_crop`'s own body until ADR-0116 amendment 02 moved it here (the crop law's
tests are unchanged, which is the proof it was a move); the module holds no drawing and no facts.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal, NamedTuple

from .facts import Picture
from .picture_crop_rules import PictureCropRules, ShotRules
from .picture_crop_rules import fits_whole as fits_whole
from .picture_crop_rules import mattering as mattering
from .picture_crop_rules import subject_trust as subject_trust
from .picture_facts import PictureSubject, of
from .shot_names import Basis, ShotName
from .type_ground import frame_share

#: Frame shares: `(x0, y0, x1, y1)`, every term a share of the picture's content frame.
Frame = tuple[float, float, float, float]

# --- the geometry the crop law always had ---------------------------------------------------

#: The subject's kept share is bucketed before it is compared, so two placements that keep it to
#: the same percent are a tie and the words break it: the order is a ranking, not a sum of weights
#: (a sum let a chart's caption outbid the chart's own title).
_KEPT_BUCKETS = 100


class Crop(NamedTuple):
    """The box a plate draws of a stated aspect, the basis it was placed on, and how it fills."""

    box: Frame
    basis: Basis
    fit: Literal["cover", "whole"]
    kept: float
    words: int
    why: str | None
    shot: ShotName


def crop_window(picture: Picture, aspect: float, rules: ShotRules | None = None) -> Crop:
    """The box of `aspect` a plate draws: the largest window that keeps what it can.

    The one geometry every crop path shares (moved here from `facts.picture_crop` unchanged): the
    largest window of `aspect` inside the content frame, slid — one free coordinate, a dozen
    candidates — to score best on the trusted subject whole, then the mattering lettering whole,
    then the word share, then the distance from the anchor. `why` names the fact when the subject
    could not be trusted, and `fit="whole"` is the one case the plate letterboxes the picture
    because no window of this aspect keeps its words.
    """
    chosen = rules or ShotRules()
    capacity = of(picture).capacity
    x0, y0, x1, y1 = frame_share(picture)
    frame = (x0, y0, x1, y1)
    frame_aspect = ((x1 - x0) * (capacity.px_w or 1)) / max(1e-6, (y1 - y0) * (capacity.px_h or 1))
    rules_for_crop = PictureCropRules(shots=chosen)
    if aspect <= 0 or frame_aspect <= 0:
        return Crop(frame, "frame", "whole", 1.0, 0, "aspect", "wide")
    trust = subject_trust(picture, rules_for_crop)
    subject = capacity.subject
    words = mattering(picture, rules_for_crop)
    size = window(frame_aspect, aspect)
    anchor_at = anchor(trust, subject, capacity.focus)
    if fits_whole(picture, aspect, rules_for_crop):
        # No placement of this aspect keeps the words: print the picture whole, never half a title.
        why = trust.why if trust.why is not None else "no_subject"
        return Crop(
            frame, "lettering", "whole", kept(picture, frame), len(words), str(why), "wide"
        )
    trusted_box = subject.box if trust.trusted and subject is not None else None
    best = max(
        candidates(size, anchor_at, trusted_box, words),
        key=lambda start: score(start, size, anchor_at, trust, subject, words),
    )
    box = _unit_box(best, size)
    share = kept_share(subject.box, box) if trust.trusted and subject is not None else 1.0
    basis: Basis = "subject" if trust.trusted else ("lettering" if words else "focus")
    why = None if trust.trusted else str(trust.why)
    return Crop(box, basis, "cover", share, len(words), why, "medium" if trust.trusted else "detail")


def kept(picture: Picture, box: Frame) -> float:
    """The share of the picture's subject a window keeps (1.0 when no subject is trusted)."""
    subject = of(picture).capacity.subject
    if subject is None or not subject_trust(picture).trusted:
        return 1.0
    return kept_share(subject.box, box)


def kept_share(box: Frame, crop: Frame) -> float:
    """The share of a box's own area that survives a crop, from 0 (gone) to 1 (whole)."""
    width = max(0.0, min(box[2], crop[2]) - max(box[0], crop[0]))
    height = max(0.0, min(box[3], crop[3]) - max(box[1], crop[1]))
    area = (box[2] - box[0]) * (box[3] - box[1])
    if area <= 0:
        return 1.0
    return round(width * height / area, 4)


def window(frame_aspect: float, aspect: float) -> tuple[float, float]:
    """The largest box of `aspect` inside the frame, as shares: `(width, height)`."""
    if aspect >= frame_aspect:
        return (1.0, frame_aspect / aspect)
    return (aspect / frame_aspect, 1.0)


def candidates(
    size: tuple[float, float],
    anchor_at: tuple[float, float],
    subject: Frame | None,
    words: Sequence[Frame],
) -> list[float]:
    """Every start worth scoring on the one free coordinate: the edges, the anchor, each box."""
    width, height = size
    along = 1 if height < 1.0 else 0
    span = height if height < 1.0 else width
    starts = [0.0, 1.0 - span, anchor_at[along] - span / 2]
    for box in ([subject] if subject is not None else []) + list(words):
        starts.append(box[along])
        starts.append(box[along + 2] - span)
    return starts


def score(
    start: float,
    size: tuple[float, float],
    anchor_at: tuple[float, float],
    trust: object,
    subject: PictureSubject | None,
    words: Sequence[Frame],
) -> tuple[int, int, int, float]:
    """A placement's rank, in the law's own order of decision (kept, words, words kept, anchor)."""
    box = _unit_box(start, size)
    along = 1 if size[1] < 1.0 else 0
    centre = (box[along] + box[along + 2]) / 2
    trusted = bool(getattr(trust, "trusted", False))
    kept = (
        round(kept_share(subject.box, box) * _KEPT_BUCKETS)
        if trusted and subject is not None
        else 0
    )
    whole = 1 if words and all(inside(one, box) for one in words) else 0
    kept_words = round(words_kept(words, box) * _KEPT_BUCKETS) if words else 0
    return (kept, whole, kept_words, -abs(centre - anchor_at[along]))


def anchor(
    trust: object, subject: PictureSubject | None, focus: tuple[float, float] | None
) -> tuple[float, float]:
    """The crop's centre: the subject's middle when trusted, else the frame's detail centre."""
    if bool(getattr(trust, "trusted", False)) and subject is not None:
        box = subject.box
        return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
    return focus if focus is not None else (0.5, 0.5)


def words_kept(words: Sequence[Frame], box: Frame) -> float:
    """The share of the mattering lettering's area a crop keeps."""
    total = sum(area(one) for one in words)
    if total <= 0:
        return 1.0
    return sum(area(one) * kept_share(one, box) for one in words) / total


def inside(box: Frame, crop: Frame) -> bool:
    """Whether a box is wholly inside a crop."""
    return (
        box[0] >= crop[0] - 1e-9
        and box[1] >= crop[1] - 1e-9
        and box[2] <= crop[2] + 1e-9
        and box[3] <= crop[3] + 1e-9
    )


def area(box: Frame) -> float:
    """A frame-share box's area."""
    return max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])



def window_at(box: Frame, aspect: float, own: float) -> Frame:
    """The largest box of `aspect` inside `box`, centred: what a host's `cover` crop shows.

    `own` is the box's pixel aspect (its shares' aspect times the file's), because a share of the
    width and a share of the height are not the same length on a frame that is not square.
    """
    width, height = _span(box)
    if not width or not height:
        return box
    current = (width / height) * own
    middle_x = (box[0] + box[2]) / 2
    middle_y = (box[1] + box[3]) / 2
    if aspect >= current:
        # Wider than the box: the width is the limit, the height gives way.
        keep = width * own / aspect
        return (box[0], middle_y - keep / 2, box[2], middle_y + keep / 2)
    # Taller than the box: the height is the limit, the width gives way.
    keep = height * aspect / own
    return (middle_x - keep / 2, box[1], middle_x + keep / 2, box[3])


def clamp(box: Frame, frame: Frame) -> Frame:
    """A box slid inside the frame without shrinking it (a shot never invents an edge)."""
    width = min(box[2] - box[0], frame[2] - frame[0])
    height = min(box[3] - box[1], frame[3] - frame[1])
    left = min(max(frame[0], box[0]), frame[2] - width)
    top = min(max(frame[1], box[1]), frame[3] - height)
    return (left, top, left + width, top + height)


def centre(box: Frame) -> tuple[float, float]:
    """A frame-share box's middle."""
    return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)


def span(box: Frame) -> tuple[float, float]:
    return (max(0.0, box[2] - box[0]), max(0.0, box[3] - box[1]))


def _unit_box(start: float, size: tuple[float, float]) -> Frame:
    """A placement in the unit frame: the free coordinate slid inside it, never through it."""
    width, height = size
    if height < 1.0:
        low = _edge(start, height)
        return (0.0, low, 1.0, low + height)
    low = _edge(start, width)
    return (low, 0.0, low + width, 1.0)


def _edge(start: float, size: float) -> float:
    """A box's start, slid inside the frame rather than through its edge."""
    return min(max(0.0, start), max(0.0, 1.0 - size))


__all__ = [
    "Crop",
    "anchor",
    "area",
    "candidates",
    "centre",
    "clamp",
    "crop_window",
    "inside",
    "kept",
    "kept_share",
    "score",
    "span",
    "window",
    "window_at",
    "words_kept",
]
