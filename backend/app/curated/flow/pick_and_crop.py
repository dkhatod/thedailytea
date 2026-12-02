"""PICK-AND-CROP: the best picture for a box, chosen and cropped by its measured facts.

The rule is one predicate over the picture's own facts (docs art-direction §5, "The best
picture for the box is chosen, not taken"):

- **subject whole** — every measured subject box is inside the crop (the mask's coverage
  weighs it, so a big subject that is mostly shown beats a tiny one that is wholly shown);
- **nothing hides the subject** — the type's column (the scrim's solid core) does not cover
  a subject box; if it would, the column takes the other side;
- **quiet region** — the column stands on the art's measured quiet rectangle when it can;
- **pixels hold the size** — a picture drawn wider than its own pixels loses the term;
- **near ties vary** — two candidates within `TIE` are chosen by the day's key, so the same
  desk does not print the same crop every morning.

The subject fact is a list by design: picture 5b states plural subjects, and a second box
plugs in with no change here.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass

from app.curated.contracts.common import Box, Reason
from app.curated.contracts.facts import Picture
from app.curated.contracts.picture_crop_rules import (
    PictureCropRules,
    ShotRules,
    fits_whole,
    mattering,
    subject_trust,
)
from app.curated.contracts.picture_facts import content_size, of
from app.curated.contracts.picture_scale import PictureScale
from app.curated.contracts.shots import Ask, ShotName, ask, offer
from app.curated.contracts.shots import kept_share as kept_share_contract
from app.curated.contracts.type_ground import frame_share, visible_share

from .picture_width import negotiated

#: Two scores this close are a tie; the day's key picks between them.
TIE = 0.25


@dataclass(frozen=True)
class Crop:
    """The chosen art, the crop's focal share, the side its type takes, and why.

    `hold` is the crop's own source pixels when they cannot fill the drawn box: the page
    then prints the art at that honest size instead of stretching it (the art-led fallback
    until the upscaler lands, docs §13 "Poster-grade art").
    """

    picture: Picture
    source: str
    focal: tuple[float, float]
    side: str
    score: float
    reason: Reason
    px_low: bool = False
    hold: tuple[int, int] | None = None
    short: Reason | None = None
    """The density the host cannot reach, when it cannot: `rendition.below_density` (D187)."""


def subject_boxes(picture: Picture) -> list[tuple[float, float, float, float]]:
    """Every measured subject box, in frame shares. One today; a list for picture 5b."""
    subject = of(picture).capacity.subject
    return [subject.box] if subject is not None else []


def _coverage(picture: Picture) -> float:
    subject = of(picture).capacity.subject
    return float(subject.coverage) if subject is not None and subject.coverage is not None else 0.0


def _centre(box: tuple[float, float, float, float]) -> tuple[float, float]:
    """A window's middle, as the focal a ground draws it at."""
    return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)


def _column(window: tuple[float, float, float, float], side: str, share: float) -> tuple:
    """The type's column in frame shares: the crop's window inset to the scrim side."""
    x0, y0, x1, y1 = window
    width = (x1 - x0) * share
    if side == "right":
        return (x1 - width, y0, x1, y1)
    return (x0, y0, x0 + width, y1)


def _hits(
    box: tuple[float, float, float, float], column: tuple[float, float, float, float]
) -> bool:
    return not (
        box[2] <= column[0] or box[0] >= column[2] or box[3] <= column[1] or box[1] >= column[3]
    )


def union_box(picture: Picture) -> tuple[float, float, float, float] | None:
    """The union of every subject box: a plural subject crops as one figure (picture 5b)."""
    boxes = subject_boxes(picture)
    if not boxes:
        return None
    return (
        min(one[0] for one in boxes),
        min(one[1] for one in boxes),
        max(one[2] for one in boxes),
        max(one[3] for one in boxes),
    )


def _focal(picture: Picture) -> tuple[float, float]:
    """The crop's centre: the `medium` shot's middle, else the measured focus, else centre.

    The shot list is the one source (`contracts/shots`): a `medium` shot exists only when the
    crop law trusts the subject, so a screenshot's text line, a logotype's glyph or a game
    frame's HUD is not followed. An untrusted picture reads the measured focus — the frame's
    centre of detail — and a picture that states none centres.
    """
    medium = offer(picture, "medium")
    if medium is not None and medium.focus is not None:
        return medium.focus
    focus = of(picture).capacity.focus
    return focus if focus is not None else (0.5, 0.5)


def score(
    picture: Picture,
    source: str,
    box: tuple[int, int, int, int],
    column_share: float,
    stated_side: str,
    density: float = 1.0,
    reference: str = "",
    preference: tuple[ShotName, ...] = ("medium", "close", "band", "wide"),
    rules: ShotRules | None = None,
    ground: bool = False,
) -> Crop:
    """One candidate scored against the box, with the crop and the side that serve it.

    `box` is the last caller-side 4-tuple in this module (the style's own `(x, y, w, h)`); it
    becomes a `Box` here, so everything downstream reads one convention (D140).
    """
    focal = _focal(picture)
    # The crop is the shot, and the shot must hold the box at its printed size (D160, ADR-0121):
    # a poster printed at 356 px from a 230 px cover is sharpened by asking the same cover for a
    # bigger file, and a cell printed at 174 px stops paying for a 460 px one (D164).
    picture = negotiated(picture, Box(*box), density=density, focal=focal)
    capacity = of(picture).capacity
    # One procedure (`contracts/shots.ask`): the box asks for its aspect and the style's
    # preference, and the choice states the shot, the window it draws and why each was refused.
    choice = ask(
        picture,
        Ask(
            aspect=box[2] / max(1, box[3]),
            prefer=preference,
            fill=True,
            shift=True,
            px=(box[2], box[3]),
            density=density,
            focal=focal,
        ),
        rules,
    )
    focal = choice.focal if choice.focal is not None else _centre(choice.box)
    window = choice.box
    shown = choice.kept
    coverage = _coverage(picture)
    boxes = subject_boxes(picture)
    quiet = capacity.quiet_region
    sides = (stated_side, "right" if stated_side == "left" else "left")
    side = next(
        (
            one
            for one in sides
            if not any(_hits(box, _column(window, one, column_share)) for box in boxes)
        ),
        stated_side,
    )
    column = _column(window, side, column_share)
    clear = 0.0 if any(_hits(box, column) for box in boxes) else 1.0
    on_quiet = 0.0
    if quiet is not None:
        qx0, qy0, qx1, qy1 = quiet.box
        on_quiet = 1.0 if not _hits((qx0, qy0, qx1, qy1), column) else 0.0
    x0, y0, x1, y1 = frame_share(picture)
    frame_aspect = ((x1 - x0) * (capacity.px_w or 1)) / max(1e-6, (y1 - y0) * (capacity.px_h or 1))
    box_aspect = box[2] / max(1, box[3])
    aspect = 1.0 / (1.0 + abs(frame_aspect - box_aspect) / max(box_aspect, 1e-6))
    # The pixels that must hold are the CROP's source pixels, not the file's: the reader
    # covers the box from the window `visible_share` names, so a 1900 px banner cropped to
    # a tall box may show ~500 px stretched to ~800 (the ruling's 1.69x). A picture that
    # states no size is not refused on a fact it never stated.
    measured = bool(capacity.px_w and capacity.px_h)
    if ground:
        # A full-bleed ground prints the file's own WIDTH across the box (a plane art or a
        # banner is drawn at `fit: width`), so the pixels that must hold are the drawn width,
        # not a crop window's: a 460 px cover cannot bleed a 794 px page at 2x, while a
        # 1900 px banner can (L2.6's rule, D187's density). A window would refuse both.
        source_w = float(capacity.px_w or 0)
        source_h = float(capacity.px_h or 0)
    else:
        source_w = (window[2] - window[0]) * (capacity.px_w or 0)
        source_h = (window[3] - window[1]) * (capacity.px_h or 0)
    # The density is the style's row (`picture_density`, design §13's twice-CSS target): the
    # served plate is compared against it, so the number a designer tunes is data, not a
    # constant here (PIONEER-STANDARD §2 law 2, D187).
    if ground:
        # A full-bleed ground is judged on the WIDTH it must span: the bleed is the page's width,
        # and the height beyond the file's own shape is the page's business (the plate hangs the
        # picture at its head or crops it). A cover whose 460 px cannot span a 794 px page at 2x
        # loses here, so a 1900 px banner wins (L2.6's rule, kept).
        holds = 1.0 if not measured or float(capacity.px_w or 0) >= box[2] * density else 0.0
    else:
        holds = (
            1.0
            if not measured or (source_w >= box[2] * density and source_h >= box[3] * density)
            else 0.0
        )
    ratio = (
        max(box[2] / max(1e-9, source_w), box[3] / max(1e-9, source_h))
        if holds == 0.0 and measured
        else 1.0
    )
    # The subject's visible AREA dominates: a big figure mostly shown beats a sliver wholly
    # shown. Pixels hold the size before the upscaler lands (AniList covers are 460 px): a
    # crop that cannot fill the box at 1:1 loses 1.5, so the honest plate wins and the
    # refusal is stated, not hidden.
    total = 3.0 * coverage * shown + 1.5 * clear + 0.5 * on_quiet + 0.5 * aspect + 1.5 * holds
    return Crop(
        picture=picture,
        source=source,
        focal=focal,
        side=side,
        score=round(total, 3),
        px_low=holds == 0.0,
        hold=(round(source_w), round(source_h)) if holds == 0.0 and measured else None,
        short=_below_density(picture, (round(source_w), round(source_h)), box, density)
        if holds == 0.0 and measured
        else None,
        reason=Reason(
            kind="art",
            code="art.crop.picked",
            params={
                "source": source,
                "shot": choice.shot.name,
                "shown": round(shown, 2),
                "coverage": round(coverage, 2),
                "side": side,
                "quiet": on_quiet > 0,
                "px_low": holds == 0.0,
                "px_ratio": round(ratio, 2),
                "score": round(total, 2),
            },
        ),
    )


def _below_density(
    picture: Picture,
    have: tuple[int, int],
    box: tuple[int, int, int, int],
    density: float,
) -> Reason:
    """Why a poster prints the largest file its host has: the density it asked for and did not get.

    The pixels are the crop's own (`have`), not the file's whole frame, so the shortfall names what
    the page spends instead of a number a reader cannot check (D187).
    """
    need = (math.ceil(box[2] * density), math.ceil(box[3] * density))
    return Reason(
        kind="art",
        code="art.rendition.below_density",
        params={
            "have": f"{have[0]}x{have[1]}",
            "need": f"{need[0]}x{need[1]}",
            "density": density,
            "box": f"{box[2]}x{box[3]}",
            "url": (picture.url or "").rsplit("/", 1)[-1] or "none",
        },
    )


def pick(
    candidates: list[tuple[Picture, str]],
    box: tuple[int, int, int, int],
    column_share: float,
    stated_side: str,
    day_key: str,
    density: float = 1.0,
    preference: tuple[ShotName, ...] = ("medium", "close", "band", "wide"),
    rules: ShotRules | None = None,
    ground: bool = False,
) -> Crop:
    """The best candidate for the box; near ties vary by the day's key."""
    usable = [
        (picture, source)
        for picture, source in candidates
        if picture.url and of(picture).affordance.refusal is None
    ]
    if not usable:
        raise ValueError("no usable picture to pick")
    scored = sorted(
        (
            score(
                picture,
                source,
                box,
                column_share,
                stated_side,
                density,
                preference=preference,
                rules=rules,
                ground=ground,
            )
            for picture, source in usable
        ),
        key=lambda one: one.score,
        reverse=True,
    )
    tied = [one for one in scored if one.score >= scored[0].score - TIE]
    if len(tied) > 1:
        digest = hashlib.sha256(day_key.encode()).digest()
        chosen = tied[digest[0] % len(tied)]
    else:
        chosen = scored[0]
    return Crop(
        picture=chosen.picture,
        source=chosen.source,
        focal=chosen.focal,
        side=chosen.side,
        score=chosen.score,
        px_low=chosen.px_low,
        hold=chosen.hold,
        short=chosen.short,
        reason=chosen.reason.model_copy(
            update={
                "params": {
                    **chosen.reason.params,
                    "others": ",".join(
                        f"{one.source}:{one.score}" for one in scored if one is not chosen
                    )
                    or "none",
                }
            }
        ),
    )


__all__ = ["Crop", "pick", "score", "subject_boxes"]


@dataclass(frozen=True)
class WholeFit:
    """The rectangle a picture that cannot be cropped prints in, and the paper it leaves.

    `box` is the picture's own rectangle inside the slot, in the slot's own pixels and in the
    primitive's own `(x, y, w, h)` order, hung at the slot's optical centre (a little above its
    middle). `air` is the spare the page states as
    designed space: the picture is never stretched into it and never letterboxed by a bar, because
    there is no picture box left to fill.
    """

    box: Box
    air: Reason


def whole_fit(
    picture: Picture,
    slot: Box,
    focal: tuple[float, float] | None = None,
    rules: PictureCropRules | None = None,
) -> WholeFit | None:
    """The rectangle a whole-fit picture prints in, or `None` when the page may crop it.

    Two questions, and either answer is "print it whole":

    1. **this plate cuts a word** — the window the reader sees (`visible_share` at `focal`, the
       renderer's own cover crop) puts any mattering lettering box outside itself. This is the
       ruled falsifier: no printed plate that states mattering lettering may cross a word's edge;
    2. **this plate cuts the subject** — the same window keeps less of a *trusted* subject than
       the shot rules' keep share (ADR-0116 §2: "a shot never cuts a subject below a stated keep
       share"). A detail plate's `cover` crop is centred and cannot be placed on this tip, so an
       off-centre figure would otherwise be amputated; the plate prints the picture whole and
       states the air it leaves (`art.picture.whole_fit {why: subject_cut}`);
    3. **no crop of this aspect keeps the words** (`contracts.picture_crop_rules.fits_whole`) —
       the stronger fact, for a caller that states no focal.

    A picture that states no pixels keeps the slot: nobody invents a proportion for a file that
    states none.
    """
    chosen = rules or PictureCropRules()
    if slot.w < 1 or slot.h < 1:
        return None
    capacity = of(picture).capacity
    words = mattering(picture, chosen)
    window = visible_share(picture, slot, focal)
    cuts = bool(words) and any(not _inside(one, window) for one in words)
    subject_cut = False
    subject = capacity.subject
    if not cuts and subject is not None:
        # The drawn window is the reader's: a plate that would keep less of the measured subject
        # than the shot rules allow prints the picture whole instead, and states the air it
        # leaves. The trust gate decides whether a page may *frame a close-up* of a subject
        # (`contracts.shots.offers`), never whether a centred crop may amputate one: the art
        # judge holds every measured subject to the same law (`critic.art.subject.stills`).
        subject_cut = kept_share_contract(subject.box, window) < chosen.shots.keep_share
    if not cuts and not subject_cut and not fits_whole(picture, slot.w / slot.h, chosen):
        return None
    if not capacity.px_w or not capacity.px_h:
        return None
    # The picture's own aspect is its CONTENT's, never the file's: a 480x360 still that carries
    # the 16:9 picture between two bands prints 16:9, and the bars are not picture (YT1).
    content_w, content_h = content_size(capacity)
    native = (content_w or capacity.px_w) / (content_h or capacity.px_h)
    if native >= slot.w / slot.h:
        drawn_w, drawn_h = slot.w, max(1, round(slot.w / native))
    else:
        drawn_w, drawn_h = max(1, round(slot.h * native)), slot.h
    spare = (slot.h - drawn_h) if drawn_h < slot.h else (slot.w - drawn_w)
    axis = "height" if drawn_h < slot.h else "width"
    x = slot.x + (slot.w - drawn_w) // 2
    y = slot.y + round((slot.h - drawn_h) * chosen.optical_share)
    trust = subject_trust(picture, chosen)
    return WholeFit(
        box=Box(x, y, drawn_w, drawn_h),
        air=Reason(
            kind="art",
            code="art.picture.whole_fit",
            params={
                "spare_px": spare,
                "axis": axis,
                "aspect": round(native, 3),
                "optical": chosen.optical_share,
                "why": (
                    "word_cut"
                    if cuts
                    else ("subject_cut" if subject_cut else str(trust.why or "words"))
                ),
            },
        ),
    )


def shot_fit(
    picture: Picture,
    box: Box,
    focal: tuple[float, float] | None = None,
    rules: PictureCropRules | None = None,
) -> tuple[Box, Reason | None]:
    """The rectangle a plate draws at its FINAL box, and the air it leaves when it must shrink.

    The same question `whole_fit` asks, asked where the page is written: a plate measured at one
    width and poured at another (an exhibit plate in a narrower column) draws a window nobody
    chose, and the law still holds — a measured subject is never amputated. The picture keeps its
    own aspect at the box's own top, the spare is stated (`art.picture.whole_fit {why}`), and a
    plate that keeps its subject is returned untouched.
    """
    whole = whole_fit(picture, box, focal, rules)
    if whole is None:
        return box, None
    return whole.box, whole.air


def whole_fit_scale(
    picture: Picture,
    slot: Box,
    scale: PictureScale,
    focal: tuple[float, float] | None = None,
    rules: PictureCropRules | None = None,
) -> tuple[Box, PictureScale]:
    """The rectangle a whole-fit picture prints in, and the scale that states why.

    A picture whose mattering words no crop of this slot keeps prints its own rectangle
    (ADR-0116's whole fit): the page keeps the rest as air it states (`art.picture.whole_fit`),
    never a letterbox bar. Every builder that places a picture calls this one helper, so a plate
    built from a form keeps a picture's words exactly as a plate built from a block does.
    """
    whole = whole_fit(picture, slot, focal, rules)
    if whole is None:
        return slot, scale
    return whole.box, scale.model_copy(
        update={"fit": "whole", "reasons": (*scale.reasons, whole.air)}
    )


def _inside(box: tuple, window: tuple) -> bool:
    """Whether a lettering box is wholly inside the window the reader sees."""
    return (
        box[0] >= window[0] - 1e-6
        and box[1] >= window[1] - 1e-6
        and box[2] <= window[2] + 1e-6
        and box[3] <= window[3] + 1e-6
    )
