"""The two ways a pin can stop a compose, as types (TASK-DK0333, TASK-DK0334).

These live beside the compose path rather than inside it for the reason the pin exists: a type is
the only thing a string cannot be. `IntentRefused` means *the engine cannot compose this*, and
`decide` answers it with the legacy paper on purpose. A pin is the reader saying *this story must
print*, so its refusals must not be catchable by that clause — and the error's payload (the pin,
the story, the offer) is data a surface can act on, not a message it has to parse.

Both are `AppError`s: the API already knows how to turn one into a problem+json response with the
status the error carries.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.core.errors import AppError


class PinUnsatisfied(AppError):
    """The reader's pin cannot be honoured, so this compose writes **nothing**.

    Deliberately **not** an `IntentRefused`, and that is the whole of `TASK-DK0333`. An
    `IntentRefused` is the engine saying "I cannot compose this", and `decide` answers it by
    letting the legacy composer print the paper — rung 2, unchanged. A pin is a request from the
    reader for *this* paper; answering it with a paper that quietly lacks what they said must print
    is the defect the reasons discipline exists to stop. So the two are different types, and a
    string comparison is how they would quietly become the same type again.

    The refusal names the story (`title` and `source` beside the id), the pin that named it, and
    what the material offered instead — three facts a reader can act on.
    """

    code = "pin_unsatisfied"
    http_status = 409

    def __init__(
        self,
        *,
        pin: Mapping[str, Any],
        story: Mapping[str, Any],
        offered: Mapping[str, Any],
    ) -> None:
        self.pin = dict(pin)
        self.story = dict(story)
        self.offered = dict(offered)
        where = self.story.get("title") or self.story.get("id")
        source = self.story.get("source")
        super().__init__(
            f"this edition cannot print {where!r}{f' from {source}' if source else ''}: it was "
            f"pinned as {pin.get('what')} for edition {pin.get('at')!r} and the material offered "
            f"{dict(offered)}"
        )


class PinSpent(AppError):
    """Another attempt spent this pin first, so this one writes nothing.

    Two composes that read the same pin both plan it; the first to write spends it, and the second
    finds it gone. Refusing by name is the only honest answer: printing it again would give the
    reader two papers for one request, and silently dropping it would be the omission this whole
    seam exists to stop (`TASK-DK0334`).
    """

    code = "pin_spent"
    http_status = 409

    def __init__(self, *, attempt: str) -> None:
        self.attempt = attempt
        super().__init__(
            f"the pin this compose honoured for {attempt!r} was already spent by another attempt: "
            "no edition is written"
        )
