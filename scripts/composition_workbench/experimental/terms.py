"""The words this workbench uses, in one place, so a surface can read them.

A structured reason is `{kind, code, params}` (the project's reason contract), and
`code` is the only part a reader ever needs to see. Codes are declared here rather
than invented at the call site for three reasons:

  * an interface (the wall, the packet, a future reader) can render a code without
    importing the module that happened to raise it;
  * a code that is not declared is a test failure, so a reason cannot become prose
    by growing a new string nobody reviewed;
  * one vocabulary means the same decision reads the same way in the wall, in the
    packet and in a task's evidence.

This module holds no logic and imports nothing from the planner. It is the shared
dictionary, not a second copy of the rules.
"""

from __future__ import annotations

from typing import Final

#: Reason kinds. A kind names *what* is being explained.
KIND_VOICE: Final = "voice"
"""Why the edition prints in this look, and whether it earned a loud page."""
KIND_GESTURE: Final = "gesture"
"""Whether the issue was given a page it could be loud on."""
KIND_PAGE: Final = "page"
"""Why one page looks the way it does: short, or printed by the last resort."""
KIND_ROLE: Final = "role"
"""The tempo role a page earned in the sequence."""
KIND_LOOK: Final = "look"
"""The look named no device for a kind, so the catalogue was widened."""
KIND_PLANNER: Final = "planner"
"""The planner could not print a kind with a curated device."""
KIND_READING: Final = "reading"
"""What a reader's eye lands on first. A prediction the page can fail."""
"""The planner could not print a kind with a curated device."""

KINDS: Final[tuple[str, ...]] = (
    KIND_VOICE,
    KIND_GESTURE,
    KIND_PAGE,
    KIND_ROLE,
    KIND_LOOK,
    KIND_PLANNER,
    KIND_READING,
)

#: What an edition prints in, chosen from the material.
CODE_PICTURE_RICH: Final = "picture-rich"
"""Large pictures are a third of the issue, so it prints as a picture paper."""
CODE_MANY_KINDS: Final = "many-kinds"
"""Three kinds of material cannot share one tempo, so the issue is expressive."""
CODE_LONG_READ: Final = "long-read"
"""A read longer than a sheet earns the quiet book voice."""
CODE_TYPE_LED: Final = "type-led"
"""Nothing in the material asked for a specialty, so the house voice prints."""
CODE_GESTURE_EARNED: Final = "gesture-earned"
"""Large pictures *and* a long read: the issue can carry a loud page."""
CODE_NO_GESTURE_EARNED: Final = "no-gesture-earned"
"""A quiet issue. Silence is not a failure."""
CODE_ONE_AXIS_BENT: Final = "one-axis-bent"
"""A loud issue moved one look weight and nothing else."""
CODE_VOICE_DID_NOT_PRINT: Final = "voice-did-not-print"
"""The material's voice produced a worse paper, so the soundest voice printed."""
CODE_CLASS_RELAXED: Final = "class-relaxed"
"""No look of the material's own class could print it, so another class printed."""
CODE_CALIBRATED: Final = "calibrated"
"""The plan reserved rows a browser measured, not rows the model predicted."""

#: What a page says about itself.
CODE_SHORT_FOR_MATERIAL: Final = "short-for-material"
"""The page ends short because the next block needs more rows than are free."""
CODE_NO_DEVICE_FOR_KIND: Final = "no-device-for-kind"
"""No curated device could print this kind; the catalogue was widened."""
CODE_NO_DEVICE_FOR_BLOCK: Final = "no-device-for-block"
"""No device could place this block at this span."""
CODE_LOOK_TOO_NARROW: Final = "look-too-narrow"
"""The look named no device for this kind, so a device outside it printed."""

#: The tempo a page earned. One per page in a sequence.
CODE_ROLE_ARRIVAL: Final = "role-arrival"
CODE_ROLE_IMMERSION: Final = "role-immersion"
CODE_ROLE_CONTRAST: Final = "role-contrast"
CODE_ROLE_SECOND_MOMENT: Final = "role-second-moment"
CODE_ROLE_QUIET: Final = "role-quiet"
CODE_ROLE_CLOSE: Final = "role-close"
CODE_ROLE_WHOLE: Final = "role-whole"

#: What a reader's focus rests on first. The reading wall's prediction, not the
#: composer's claim: a page can fail it.
CODE_FOCUS_POSTER: Final = "focus-poster"
CODE_FOCUS_PLATE: Final = "focus-plate"
CODE_FOCUS_HEADLINE: Final = "focus-headline"
CODE_FOCUS_CONTINUATION: Final = "focus-continuation"
CODE_FOCUS_TEXT: Final = "focus-text"

REASONS: Final[dict[str, str]] = {
    CODE_PICTURE_RICH: "the issue is a third large pictures",
    CODE_MANY_KINDS: "three or more kinds of material",
    CODE_LONG_READ: "a read longer than a sheet",
    CODE_TYPE_LED: "no specialty in the material",
    CODE_GESTURE_EARNED: "large pictures and a long read",
    CODE_NO_GESTURE_EARNED: "a quiet issue",
    CODE_ONE_AXIS_BENT: "one weight moved for a loud issue",
    CODE_VOICE_DID_NOT_PRINT: "the material's voice printed a worse paper",
    CODE_CLASS_RELAXED: "no look of the material's class could print the issue",
    CODE_CALIBRATED: "the rows came from the drawn page",
    CODE_SHORT_FOR_MATERIAL: "the next block cannot fit the room left",
    CODE_NO_DEVICE_FOR_KIND: "no curated device prints this kind",
    CODE_NO_DEVICE_FOR_BLOCK: "no device places this block at this span",
    CODE_LOOK_TOO_NARROW: "the look named no device for this kind",
    CODE_ROLE_ARRIVAL: "the edition opens",
    CODE_ROLE_IMMERSION: "the reader is inside a story",
    CODE_ROLE_CONTRAST: "the page changes the pace",
    CODE_ROLE_SECOND_MOMENT: "a second moment earns the page",
    CODE_ROLE_QUIET: "the page settles",
    CODE_ROLE_CLOSE: "the edition closes",
    CODE_ROLE_WHOLE: "one story holds the sheet",
    CODE_FOCUS_POSTER: "a picture carries the first look",
    CODE_FOCUS_PLATE: "the plate carries the first look",
    CODE_FOCUS_HEADLINE: "the headline carries the first look",
    CODE_FOCUS_CONTINUATION: "the continuation carries the first look",
    CODE_FOCUS_TEXT: "the text carries the first look",
}

#: Every code a reason may carry. A code outside this set is a defect: the wall and
#: the packet render codes, not sentences, and an undeclared one reads as noise.
CODES: Final[tuple[str, ...]] = tuple(REASONS)


def describe(code: str) -> str:
    """The one-line meaning of a code, for a human reading the wall."""
    return REASONS.get(code, code)


def reason(reason_kind: str, code: str, **params: object) -> dict[str, object]:
    """Build a structured reason, refusing a kind or code outside the vocabulary.

    The first parameter is `reason_kind`, not `kind`, because a reason's params may
    carry a `kind` of their own — the kind of *material* a page could not print.
    """
    if reason_kind not in KINDS:
        raise ValueError(f"unknown reason kind {reason_kind!r}")
    if code not in REASONS:
        raise ValueError(f"unknown reason code {code!r}")
    return {"kind": reason_kind, "code": code, "params": params}


__all__ = [
    "CODES",
    "KINDS",
    "KIND_GESTURE",
    "KIND_LOOK",
    "KIND_PAGE",
    "KIND_PLANNER",
    "KIND_READING",
    "KIND_ROLE",
    "KIND_VOICE",
    "REASONS",
    "describe",
    "reason",
]
