"""A shot the picture offers: one named window, its basis and the pixels it holds (ADR-0116).

A crop used to be a consequence: the layout picked a box and the picture was cut to fill it. Here
the picture **offers** a short shot list, like a film's, and a layout **asks** for a shot:

| shot | what it frames | offered when |
|---|---|---|
| `wide` | the picture's content frame, whole | always: the one shot an untrusted subject keeps |
| `medium` | the subject with the camera's air | the subject is trusted |
| `close` | the subject tight | the subject is trusted and the frame can hold it |
| `band` | the frame's width through the subject's eye line | the subject is trusted |
| `detail` | the largest mattering lettering box | lettering |
| `quiet` | the measured quiet rectangle: where type stays legible | a quiet region is measured |

**The camera operator's rules are rows** (`ShotRules`), not taste in code: `eye_line` puts the
subject's top a third down the shot (headroom), `close_foot`/`medium_foot` are the air below the
subject, `close_side`/`medium_side` the air beside it, and `keep_share` is what a shot may not cut
of a subject it claims to show. Two rules the facts cannot yet speak are named, never guessed:
the subject's *facing* (lead room) and its *joints* (no amputation at the chin, wrist or knee), so
a `close` shot keeps the whole box (`kept` 1.0) and a shot that cannot is refused by name.

**One procedure, every crop path.** `crop_window` is the geometry the crop law always had (the
largest window of an aspect that keeps the subject and its words); `offers` states what the
material can give; `ask` is the negotiation that picks a preferred shot and states
`shot.chosen {name, basis}` or `shot.refused {name, cause}` (ADR-0121 §3-4). `facts.picture_crop`
and `flow.pick_and_crop` are readers of this module, so a plate and a poster cannot disagree.

The module sits in the contracts layer because both `facts` and `flow` may import it and neither
may import the other (import-linter); the numbers live in `ShotRules`, which
`contracts.picture_crop_rules.PictureCropRules` carries, so a caller that holds the crop rules
holds the shot rules and no second row object appears.

    shot = next(one for one in offers(picture) if one.name == "close")
    shot.px_at((400, 300), 2.0)                 # the source pixels this shot prints at 2x
    ask(picture, Ask(aspect=400 / 643, fill=True, px=(400, 643)))   # the page end's hole
"""

from __future__ import annotations

from typing import NamedTuple

from pydantic import Field

from .common import CuratedModel, Px, Reason
from .facts import Picture
from .picture_crop_rules import PictureCropRules
from .picture_crop_rules import ShotRules as ShotRules
from .picture_crop_rules import fits_whole as fits_whole
from .picture_crop_rules import mattering as mattering
from .picture_crop_rules import subject_trust as subject_trust
from .picture_facts import of
from .shot_names import PREFER, Basis, ShotName
from .type_ground import frame_share
from .windows import area as area
from .windows import centre as centre
from .windows import clamp as clamp
from .windows import crop_window as crop_window
from .windows import inside as inside
from .windows import kept_share as kept_share
from .windows import span as span
from .windows import window as window
from .windows import window_at as window_at
from .windows import words_kept as words_kept

#: Frame shares: `(x0, y0, x1, y1)`, every term a share of the picture's content frame.
Frame = tuple[float, float, float, float]


class Shot(CuratedModel):
    """One offered window: its name, its box in frame shares, its basis and its pixels."""

    name: ShotName
    box: Frame
    basis: Basis
    kept: float = Field(default=1.0, ge=0.0, le=1.0)
    px_w: Px | None = None
    px_h: Px | None = None
    aspect: float = Field(gt=0.0, description="The box's width over height, in pixels.")
    focus: tuple[float, float] | None = Field(
        default=None,
        description=(
            "The point the shot frames: the subject's middle, the word's, the quiet region's. A "
            "ground places the window with it (`background-position`), so a shot states where its "
            "own subject sits and the reader needs no second guess."
        ),
    )
    reason: Reason | None = None

    def px_at(self, size: tuple[int, int]) -> tuple[float, float]:
        """The source pixels this shot has for a box of `size` (a width and a height in px).

        The box a host draws is not always the shot's own box (a `fill` ask cuts it), so the
        answer is the share of the shot the asked aspect keeps, times the pixels the shot states.
        """
        width, height = size
        if not self.px_w or not self.px_h:
            return (0.0, 0.0)
        need = width / max(1, height)
        own = self.px_w / max(1, self.px_h)
        if need >= own:
            # Wider than the shot: its width is the limit, its height gives way.
            return (float(self.px_w), round(self.px_w / need, 2))
        return (round(self.px_h * need, 2), float(self.px_h))

    def holds(
        self, size: tuple[int, int], rules: ShotRules, density: float = 1.0
    ) -> tuple[bool, float]:
        """Whether the shot's pixels hold a box of `size` at `density`, and the upscale it needs.

        A shot that needs no more than `rules.upscale_max` is enlarged (`core/upscale.py`,
        ADR-0116 §2) and the plan states the factor; one that needs more is refused.
        """
        have_w, have_h = self.px_at(size)
        if not have_w or not have_h:
            return True, 1.0  # a picture that states no pixels is not refused on a fact it lacks
        need = max(size[0] * density / have_w, size[1] * density / have_h)
        return need <= rules.upscale_max, round(need, 2)


class Ask(CuratedModel):
    """What a layout requests: a box, a preference, and whether the box or the shot wins."""

    aspect: float = Field(gt=0.0, description="The box's width over height.")
    prefer: tuple[ShotName, ...] = Field(default=PREFER)
    fill: bool = Field(
        default=False,
        description=(
            "True: the box's aspect is drawn (a hole to fill) and the shot is cut to it. "
            "False: the box takes the shot's own aspect (the material is never forced)."
        ),
    )
    px: tuple[Px, Px] | None = None
    density: float = Field(default=1.0, ge=1.0)
    min_keep: float | None = Field(default=None, description="None takes `ShotRules.keep_share`.")
    shift: bool = Field(
        default=False,
        description=(
            "Whether the host can place the window off the frame's centre (a ground draws it with "
            "`background-position`; a detail plate's `cover` crop cannot). False: the preference "
            "is refused by name and the frame's own shot answers, because a centred host cannot "
            "draw the shot it would prefer."
        ),
    )
    focal: tuple[float, float] | None = Field(
        default=None,
        description=(
            "Where the host places the window's own focal share (a ground's "
            "`background-position`). None centres the window on the frame, which is the crop a "
            "detail plate draws."
        ),
    )


class Choice(NamedTuple):
    """The negotiation's answer: the shot, the window drawn, the aspect the box should take."""

    shot: Shot
    box: Frame
    aspect: float
    focal: tuple[float, float] | None
    kept: float
    reasons: tuple[Reason, ...]

    def reason(self, code: str = "shot.chosen") -> Reason:
        """The one reason a caller stamps: the first one with `code`."""
        return next((one for one in self.reasons if one.code == code), self.reasons[-1])


# --- the offers -----------------------------------------------------------------------------


def offers(picture: Picture, rules: ShotRules | None = None) -> tuple[Shot, ...]:
    """The shot list this picture offers, in the order a layout meets it.

    Measured from the picture's own facts and never invented: an untrusted subject (a screenshot,
    a logotype, a picture made of its words) offers `wide`, plus a `detail` when lettering or the
    detail centre places one — never an invented close-up (ADR-0116 §5). The boxes are clamped to
    the content frame, and a shot whose own pixels fall below the plate's floor is still offered
    (the negotiation refuses it at that size, with the size it had).
    """
    chosen = rules or ShotRules()
    capacity = of(picture).capacity
    x0, y0, x1, y1 = frame_share(picture)
    frame = (x0, y0, x1, y1)
    px_w, px_h = capacity.px_w, capacity.px_h
    subject = capacity.subject
    trust = subject_trust(picture)
    out = [_shot("wide", frame, "frame", 1.0, px_w, px_h, focus=centre(frame))]
    if trust.trusted and subject is not None:
        for name, foot, side in (
            ("medium", chosen.medium_foot, chosen.medium_side),
            ("close", chosen.close_foot, chosen.close_side),
        ):
            box = _figure(subject.box, foot, side, chosen.eye_line, frame)
            kept = kept_share(subject.box, box)
            middle = centre(subject.box)
            if kept >= chosen.keep_share:
                out.append(_shot(name, box, "subject", kept, px_w, px_h, focus=middle))
            else:
                # The camera cannot frame it: the box met the frame's own edge, so the subject
                # would be cut. The refusal names the shot the caller asked for.
                out.append(
                    _shot(
                        name,
                        box,
                        "subject",
                        kept,
                        px_w,
                        px_h,
                        reason=_refusal(name, "amputation", kept=kept, min_keep=chosen.keep_share),
                        focus=middle,
                    )
                )
        # A band is a strip THROUGH the subject by design (the eye line), so it states what it
        # keeps and never refuses on the keep share: the caller that asks for one says so.
        band = _band(subject.box, chosen.band_share, frame, chosen.eye_line)
        out.append(
            _shot(
                "band",
                band,
                "subject",
                kept_share(subject.box, band),
                px_w,
                px_h,
                focus=centre(subject.box),
            )
        )
    detail = _detail(picture, chosen, frame)
    if detail is not None:
        kept = kept_share(subject.box, detail) if subject is not None and trust.trusted else 1.0
        out.append(_shot("detail", detail, "lettering", kept, px_w, px_h, focus=centre(detail)))
    quiet = capacity.quiet_region
    if quiet is not None:
        box = clamp(tuple(quiet.box), frame)
        kept = kept_share(subject.box, box) if subject is not None and trust.trusted else 1.0
        out.append(_shot("quiet", box, "quiet", kept, px_w, px_h, focus=centre(box)))
    return tuple(out)


def offer(picture: Picture, name: ShotName, rules: ShotRules | None = None) -> Shot | None:
    """One shot by name, or `None` when the material does not offer it."""
    return next((one for one in offers(picture, rules) if one.name == name), None)


# --- the negotiation ------------------------------------------------------------------------


def ask(picture: Picture, request: Ask, rules: ShotRules | None = None) -> Choice:
    """Pick the best preferred shot that holds the ask; state every refusal (ADR-0121 §3-4).

    `fill` decides what the box is: with it, the page draws the asked aspect and the shot is cut
    to it; without it the box takes the shot's own aspect, so the material is never forced. A
    shot is skipped when the material does not offer it, when it would cut the subject below the
    keep share, or when its pixels cannot hold the box even enlarged by `upscale_max`.
    """
    chosen = rules or ShotRules()
    offered = {one.name: one for one in offers(picture, chosen)}
    keep = chosen.keep_share if request.min_keep is None else request.min_keep
    frame = frame_share(picture)
    capacity = of(picture).capacity
    file_aspect = ((frame[2] - frame[0]) * (capacity.px_w or 1)) / max(
        1e-6, (frame[3] - frame[1]) * (capacity.px_h or 1)
    )
    refusals: list[Reason] = []
    for name in request.prefer:
        shot = offered.get(name)
        if shot is None:
            refusals.append(_refusal(name, "not_offered"))
            continue
        if shot.reason is not None and shot.reason.code == "shot.refused":
            refusals.append(shot.reason)
            continue
        if request.fill and not request.shift:
            # A centred host draws one window whatever it prefers: the shot's own placement
            # cannot be drawn, so the preference is refused by name and the frame answers below.
            refusals.append(_refusal(name, "cannot_place", fill=True))
            continue
        window, focal = _drawn(shot, request, frame, file_aspect)
        kept = _kept(picture, window)
        if kept < keep:
            refusals.append(_refusal(name, "subject_cut", kept=kept, min_keep=keep))
            continue
        if request.px is not None:
            holds, upscale = shot.holds(request.px, chosen, request.density)
            if not holds:
                refusals.append(
                    _refusal(
                        name,
                        "pixels_short",
                        need=f"{request.px[0]}x{request.px[1]}",
                        upscale=upscale,
                    )
                )
                continue
        else:
            upscale = 1.0
        aspect = _pixel_aspect(window, shot, file_aspect)
        return Choice(
            shot=shot,
            box=window,
            aspect=aspect,
            focal=focal,
            kept=kept,
            reasons=(
                *refusals,
                _chosen(
                    shot,
                    kept=kept,
                    aspect=aspect,
                    fill=request.fill,
                    focal=focal,
                    upscale=upscale,
                ),
            ),
        )
    # Nothing holds: the frame's own shot, at its own aspect. The layout is the one that changes
    # (the box takes the picture's proportion), and every refusal is stated beside the choice.
    wide = offered["wide"]
    window, focal = _drawn(wide, request, frame, file_aspect, own_aspect=True)
    kept = _kept(picture, window)
    return Choice(
        shot=wide,
        box=window,
        aspect=_pixel_aspect(window, wide, file_aspect),
        focal=focal,
        kept=kept,
        reasons=(
            *refusals,
            _chosen(
                wide, kept=kept, aspect=wide.aspect, fill=request.fill, focal=focal, fallback=True
            ),
        ),
    )


# --- the small private geometry -------------------------------------------------------------


def _shot(
    name: ShotName,
    box: Frame,
    basis: Basis,
    kept: float,
    px_w: int | None,
    px_h: int | None,
    reason: Reason | None = None,
    focus: tuple[float, float] | None = None,
) -> Shot:
    """One offer, with its aspect stated in PIXELS: the unit every layout asks in."""
    width, height = span(box)
    own_w = (box[2] - box[0]) * px_w if px_w else 0.0
    own_h = (box[3] - box[1]) * px_h if px_h else 0.0
    aspect = (own_w / own_h) if own_w and own_h else ((width / height) if height else 1.0)
    return Shot(
        name=name,
        box=tuple(round(one, 4) for one in box),
        basis=basis,
        kept=round(kept, 4),
        px_w=round(own_w) if px_w else None,
        px_h=round(own_h) if px_h else None,
        aspect=round(aspect, 4),
        focus=focus if focus is not None else centre(box),
        reason=reason,
    )


def _figure(subject: Frame, foot: float, side: float, eye_line: float, frame: Frame) -> Frame:
    """The subject's box framed like a camera operator frames a figure.

    The subject's top sits `eye_line` of the way down the shot (headroom), the air below it is
    `foot` of the shot's height, and `side` is the air beside it as a share of its width. Solved
    rather than added, so the eye line holds whatever the subject's own height is.
    """
    height = (subject[3] - subject[1]) / max(1e-6, 1.0 - eye_line - foot)
    top = subject[1] - eye_line * height
    width = (subject[2] - subject[0]) * (1.0 + 2 * side)
    middle = (subject[0] + subject[2]) / 2
    return clamp((middle - width / 2, top, middle + width / 2, top + height), frame)


def _band(subject: Frame, share: float, frame: Frame, eye_line: float) -> Frame:
    """A wide strip through the subject's eye line, the frame's own width.

    The centre is the same headroom row a framed figure uses (`eye_line` down from the subject's
    top), so a band on a standing figure shows its head rather than its waist: a cinema band is
    the eyes, the frame's width and a strip of the world beside them.
    """
    middle = subject[1] + (subject[3] - subject[1]) * eye_line
    top = middle - share / 2
    return clamp((frame[0], top, frame[2], top + share), frame)


def _detail(picture: Picture, rules: ShotRules, frame: Frame) -> Frame | None:
    """The detail a caption would name: the largest mattering word box, or nothing.

    A detail is a *named* thing the picture itself states (ADR-0116 §5): a drawn word, a
    logotype, a caption band. The measured detail centre is not a name, so it offers no shot —
    a `detail_share` window about it is named as a gap (EXTENSIBILITY-GAPS G44) rather than
    invented here.
    """
    words = mattering(picture, PictureCropRules(shots=rules))
    if not words:
        return None
    return clamp(max(words, key=area), frame)


def _drawn(
    shot: Shot,
    request: Ask,
    frame: Frame,
    file_aspect: float,
    *,
    own_aspect: bool = False,
) -> tuple[Frame, tuple[float, float] | None]:
    """The window this host draws: the asked aspect (or the shot's), placed, inside the frame.

    The window is the picture's own cover crop at that aspect — what the reader draws — placed at
    the shot's centre when the host can shift (`Ask.shift`), else at the frame's centre. A shot
    that cannot be placed is refused by `ask` before this call, so a centred host never reaches
    here with a preference. The aspect is in pixels, like every dimension a layout asks in.
    """
    x0, y0, x1, y1 = frame
    frame_aspect = file_aspect
    aspect = shot.aspect if own_aspect else (request.aspect if request.fill else shot.aspect)
    width, height = window(frame_aspect, aspect)
    if request.fill and request.shift:
        middle = (
            (shot.box[0] + shot.box[2]) / 2,
            (shot.box[1] + shot.box[3]) / 2,
        )
    else:
        middle = ((x0 + x1) / 2, (y0 + y1) / 2)
    box = clamp(
        (
            middle[0] - width / 2,
            middle[1] - height / 2,
            middle[0] + width / 2,
            middle[1] + height / 2,
        ),
        frame,
    )
    focal = None
    if request.focal is not None and request.shift:
        # The host places the window with its own focal share: a ground's `background-position`.
        fx, fy = request.focal
        box = clamp(
            (fx - width * fx, fy - height * fy, fx + width * (1 - fx), fy + height * (1 - fy)),
            frame,
        )
        focal = request.focal
    return box, focal


def _pixel_aspect(box: Frame, shot: Shot, file_aspect: float) -> float:
    """A window's aspect in pixels: its shares' aspect times the file's own."""
    width, height = span(box)
    if not height:
        return shot.aspect
    return round((width / height) * file_aspect, 4)


def _kept(picture: Picture, box: Frame) -> float:
    """The share of the picture's trusted subject a window keeps."""
    subject = of(picture).capacity.subject
    if subject is None or not subject_trust(picture).trusted:
        return 1.0
    return kept_share(subject.box, box)


def _reason(code: str, **params: float | int | str | bool | None) -> Reason:
    """The structured reason a shot states: `{kind, code, params}`, never prose."""
    kept = {k: v for k, v in params.items() if v is not None}
    return Reason(kind="facts", code=code, params=kept)


def _chosen(
    shot: Shot,
    *,
    kept: float,
    aspect: float,
    fill: bool,
    focal: tuple[float, float] | None,
    upscale: float = 1.0,
    fallback: bool = False,
) -> Reason:
    return _reason(
        "shot.chosen",
        name=shot.name,
        basis=shot.basis,
        kept=round(kept, 3),
        aspect=round(aspect, 3),
        fill=fill,
        focal=None if focal is None else f"{round(focal[0], 3)},{round(focal[1], 3)}",
        upscale=upscale if upscale > 1.0 else None,
        fallback=True if fallback else None,
    )


def _refusal(name: str, cause: str, **params: float | int | str | bool | None) -> Reason:
    return _reason("shot.refused", name=name, cause=cause, **params)


__all__ = [
    "PREFER",
    "Ask",
    "Basis",
    "Choice",
    "Shot",
    "ShotName",
    "ShotRules",
    "area",
    "ask",
    "crop_window",
    "inside",
    "kept_share",
    "offer",
    "offers",
    "window_at",
    "words_kept",
]
