"""What a picture offers a page that draws it big, read once (ADR-0121's offers).

The wall and the feature page both ask one question of a still — *what shape must a cell be to
keep this picture whole?* — and one of them must not keep its own copy of the answer. So the
offer is read here, once: the file's own pixels, its sharpness, its subject and whether the crop
law trusts it, and the **envelope**, the box a cell must not cut.

`envelope_of` and `survives` are the contract the layout negotiates with: a cell whose shape the
envelope survives takes the picture; a cell it does not is a camera move the picture refuses.
`still_of` reads the trust and the words from `contracts/picture_crop_rules.py` rather than
deciding them again, so a wall and a body plate never disagree about a face or a caption.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.picture_crop_rules import mattering, subject_trust
from app.curated.contracts.picture_facts import content_size, of


@dataclass(frozen=True)
class Still:
    """What one still offers, read in ONE place so a stronger reader swaps in as data.

    ML1's model (subject trust on game frames and anime, an embedding for "the strongest
    still") replaces the body of `still_of` and nothing else: the wall and the feature page
    read this record, never a fact field of their own.
    """

    url: str
    native_px: tuple[int, int] | None
    sharpness: float | None
    #: Where the subject is, as shares of the file, when the picture facts state it.
    focus: tuple[float, float] | None
    lettering: bool
    trusted: bool
    #: The smallest box that must survive a crop, as shares of the file: the subject and the
    #: words it must keep, plus the stated margin. An untrusted subject grows it to the frame.
    envelope: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)
    content_px: tuple[int, int] | None = None


def envelope_of(
    focus: tuple[float, float] | None, lettering: bool, margin: float
) -> tuple[float, float, float, float]:
    """A picture's crop envelope: the box a cell must not cut (shares of the file).

    A thumbnail is a designed object: its creator has already placed the face and the words
    where they matter, usually centred. So the envelope is the subject (the stated focus) and,
    when the picture's words matter, the whole width their line runs across, plus a margin. An
    untrusted subject makes the envelope the whole frame: a wall never guesses a face out of
    frame, it gives such a picture a cell that keeps everything.
    """
    if focus is None:
        return (0.0, 0.0, 1.0, 1.0)
    half = 0.5 + margin
    x0, x1 = max(0.0, focus[0] - half * 0.5), min(1.0, focus[0] + half * 0.5)
    y0, y1 = max(0.0, focus[1] - half * 0.5), min(1.0, focus[1] + half * 0.5)
    if lettering:
        x0, x1 = 0.0, 1.0
    return (round(x0, 3), round(y0, 3), round(max(x1, x0 + 0.2), 3), round(max(y1, y0 + 0.2), 3))


def envelope_aspect(still: Still) -> float:
    """The shape the still offers: its content frame when its lettering must stay whole.

    A pillarboxed or letterboxed file states its content frame separately (`content_px`): the
    bars are not picture, so the board reads the content shape the whole-fit crop also reads.
    """
    frame_px = still.content_px or still.native_px
    if still.lettering and frame_px is not None:
        return frame_px[0] / frame_px[1]
    x0, y0, x1, y1 = still.envelope
    width = (x1 - x0) or 1.0
    height = (y1 - y0) or 1.0
    if frame_px is None:
        return width / height
    return (width * frame_px[0]) / (height * frame_px[1])


def survives(cell: tuple[int, int, int, int], still: Still, tolerance: float) -> bool:
    """Whether a cell's shape keeps the picture's envelope: its own aspect, within tolerance."""
    if cell[2] <= 0 or cell[3] <= 0:
        return False
    cell_aspect = cell[2] / cell[3]
    wanted = envelope_aspect(still)
    if wanted <= 0:
        return True
    ratio = max(cell_aspect / wanted, wanted / cell_aspect)
    return ratio <= tolerance


def still_of(item: ItemFacts, *, margin: float = 0.12) -> Still | None:
    """The one reading of a picture's facts: pixels, sharpness, subject and its trust.

    The trust and the words are the crop law's own (`contracts/picture_crop_rules.py`), read
    through its two predicates rather than re-decided here: `subject_trust` says whether a crop
    may move to the subject, and `mattering` says which lettering a crop must keep. A wall that
    keeps its own copy of either rule is a second rule, and the two drift.
    """
    picture = item.picture
    if picture is None or not (picture.url or "").strip():
        return None
    capacity = of(picture).capacity
    native = (
        (capacity.px_w, capacity.px_h)
        if capacity.px_w is not None and capacity.px_h is not None
        else None
    )
    content = content_size(capacity)
    content_px = (
        (content[0], content[1]) if content[0] is not None and content[1] is not None else None
    )
    focus = tuple(capacity.focus) if capacity.focus is not None else None
    trust = subject_trust(picture)
    lettering = bool(mattering(picture))
    return Still(
        url=picture.url or "",
        native_px=native,
        sharpness=capacity.sharpness,
        content_px=content_px,
        focus=focus,
        #: A picture whose words matter is printed whole; the crop law says so or it does not.
        lettering=lettering,
        #: A stated, trusted subject may be cropped to it; an untrusted one keeps the frame.
        trusted=trust.trusted,
        envelope=envelope_of(focus, lettering, margin),
    )


def weight_of(item: ItemFacts, path: str) -> float:
    """The fact that sizes a screen, as a number. A path the facts state no value for is 0.

    `facts.length` is a typed Length, so the walk takes its `value`; a plain number (an
    episode count, a colour share) is taken as it stands. A path is data, so a second desk
    sizes its wall by naming its own fact and nothing here changes.
    """
    if not path.startswith("facts."):
        return 0.0
    value: object = item
    for name in path[len("facts.") :].split("."):
        value = getattr(value, name, None)
        if value is None:
            return 0.0
    for name in ("value", "minutes"):
        inner = getattr(value, name, None)
        if isinstance(inner, int | float):
            return float(inner)
    return float(value) if isinstance(value, int | float) else 0.0
