"""Which picture leads a plate, and which shot a frame draws: the exhibit's two asks.

One responsibility, split from `flow/exhibit.py` when the D211 selection row and the shot ask
pushed that module past its 700-line ceiling: the plate's *material* decisions. The plate's
geometry (the 422 px anchor, the two details, the keyed index) stays in `exhibit.py`.

Two rules live here, both data:

- **Which picture leads** (`contracts.picture_crop_rules.ExhibitRules`, D211/G36): the article's
  own lead photo wins; an in-body picture leads only when there is no printable lead or the story
  is told in pictures; a lettered or marked picture never beats a photo.
- **Which shot a frame draws** (`contracts.shots`): a frame asks for the picture at its own aspect
  and, when that window would cut the measured subject, takes the shot's own aspect instead
  (ADR-0121 §3: the layout changes, never the material). The choice is stated on the frame.
"""

from __future__ import annotations

from collections.abc import Sequence

from app.curated.contracts.common import Box, Reason
from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.picture_crop_rules import (
    ExhibitRules,
    PictureCropRules,
    subject_trust,
    words_share,
)
from app.curated.contracts.picture_facts import of, src_key
from app.curated.contracts.shots import Ask, Choice, ask, kept_share
from app.curated.contracts.style import Style
from app.curated.contracts.type_ground import visible_share

#: The two facts that make a picture lettered or a mark: it never leads a plate over a photo.
LETTERED: tuple[str, ...] = ("kind", "words")


def printable(picture: Picture) -> bool:
    """Whether a plate may print this picture as a photograph: not a mark, not its own words.

    The trust row answers "may a crop follow this picture's subject"; this is the plate's own
    question — may this file be the anchor over another picture — and it is stricter: a mark
    (`kind`), a screenshot, and any picture whose mattering lettering covers the words share are
    all "lettered", whether or not a subject was measured (a title card states lettering and
    often no subject at all).
    """
    if subject_trust(picture).why == "kind":
        return False
    return words_share(picture) < PictureCropRules().words_share


def order(
    item: ItemFacts, pictures: Sequence[Picture], rows: ExhibitRules | None = None
) -> tuple[Picture, ...]:
    """The plate's pictures in the order it draws them: D211's three clauses, as rows.

    `pictures` arrives in reading order with the item's own lead first (`exhibit.stills`). The
    lead keeps that place when it can print; a lettered or marked lead yields it to the article's
    first photograph; and when the story is told in pictures (most of its pictures are in its
    body) the body's own order leads, because the pictures *are* the story.
    """
    chosen = rows or ExhibitRules()
    found = list(pictures)
    if not chosen.lead_wins or not found:
        return tuple(found)
    lead = item.picture
    lead_key = src_key(lead.url) if lead is not None else ""
    first = found[0]
    if not lead_key or src_key(first.url) != lead_key:
        return tuple(found)  # the plate has no lead of its own to defend
    body = found[1:]
    if chosen.lettered_cannot_lead and not printable(first):
        photo = next((one for one in body if printable(one)), None)
        if photo is not None:
            return (photo, *[one for one in found if one is not photo])
        return tuple(found)
    told_in_pictures = bool(body) and len(body) / len(found) >= chosen.gallery_share
    if told_in_pictures:
        return (*tuple(body), first)
    return tuple(found)


def frame_height(
    style: Style, picture: Picture, width_px: int, asked_px: int
) -> tuple[int, Choice | None]:
    """The height a plate's frame takes for this picture, and the shot choice that decided it.

    The frame asks for the picture at its own aspect (the layout's ask, ADR-0121 §2). When that
    window would cut the measured subject, the frame takes the shot's own aspect instead — a
    taller or wider frame, never a deeper crop — and the choice is stated. A picture with no
    trusted subject, or one whose words no frame keeps, keeps the frame it was given (the whole-fit
    helper handles the words).
    """
    # 1. Does the frame the plate asked for already keep the subject? The reader draws a
    #    centred `cover` window, so the question is measured on exactly that window.
    window = visible_share(picture, Box(0, 0, width_px, asked_px))
    subject = of(picture).capacity.subject
    kept = 1.0 if subject is None else kept_share(subject.box, window)
    if kept >= style.shot_rules.keep_share:
        return asked_px, None
    # 2. It does not: the frame takes the shot's own aspect, and the choice states both.
    choice = ask(
        picture,
        Ask(aspect=width_px / max(1, asked_px), prefer=tuple(style.shot_rules.prefer), fill=False),
        style.shot_rules,
    )
    height = max(1, round(width_px / max(1e-6, choice.aspect)))
    return height, choice


def frame_reasons(choice: Choice | None) -> tuple[Reason, ...]:
    """The reasons a frame states for its shot, or none when the frame asked nothing."""
    return () if choice is None else choice.reasons


def quiet_title(style: Style, picture: Picture) -> Choice:
    """The ask a title makes of a picture: its calm water first, its subject's framing second.

    A title stands in the picture's measured quiet region when the picture states one (G33): the
    region is a fact (`capacity.quiet_region`), and the shot list offers it. The choice names the
    region's shot, so the page states where its type stands and the critic can measure the same
    window.
    """
    return ask(
        picture,
        Ask(aspect=1.0, prefer=("quiet", "medium"), fill=False, min_keep=0.0),
        style.shot_rules,
    )


def capacity_of(picture: Picture) -> tuple[int | None, int | None]:
    """The picture's own pixel pair, for a caller that states a frame's need."""
    return (of(picture).capacity.px_w, of(picture).capacity.px_h)


__all__ = [
    "LETTERED",
    "capacity_of",
    "frame_height",
    "frame_reasons",
    "order",
    "printable",
    "quiet_title",
]
