"""The pin a paper's settings carry: its shape, and nothing else.

A **setting** is a rule for every edition; a **pin** is *this* edition's exception, remembered so
an archive re-renders the same paper (TASK-DK0301 §"The pin", approved by the owner). This module
owns one thing: what a pin may say. The settings validator asks `read_pin`, and a setting it
accepts is a pin the paper can state.

**Absent is not malformed.** `None` or a deliberately empty object means "no pin"; anything else
that names itself a pin and cannot be honoured is refused **at save**, naming the key and the
value it was given. A typo must never quietly become "no pin", and an identifier is never coerced:
`None` is not an item, and `7` is not one either.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import cast

#: The pin's own keys. One author of the shape: the settings validator asks `read_pin`, so a
#: setting and a plan cannot disagree about what a pin may say (`TASK-DK0326`).
PIN_KEYS = frozenset({"lead", "must_print", "version", "at"})


@dataclass(frozen=True)
class Pin:
    """One edition's exception: the story that leads, the stories that must print, and `at`.

    **A pin names the ITEM, not the version** (`TASK-DK0334`, the owner's ruling). A story that
    updates is still the story the reader wanted; `version` is what the reader *saw* when they
    pinned it. There is no exact-version mode.
    """

    lead: str | None = None
    must_print: tuple[str, ...] = ()
    #: The version the reader saw when they pinned the lead, if the surface told us. The id above
    #: is the item, and the item is what is honoured.
    version: str | None = None
    #: The edition this pin decides, as the owner wrote it.
    at: str = ""


class PinShapeError(ValueError):
    """The setting carries something that looks like a pin and is not one (`TASK-DK0335`)."""

    def __init__(self, key: str, value: object, why: str) -> None:
        self.key = key
        self.value = value
        super().__init__(f"{f'pin.{key}' if key else 'pin'} is {value!r}: {why}")


def read_pin(settings: object) -> Pin | None:
    """The pin a paper's settings carry, or `None` when they carry none.

    The pin sits under its own key (`{"pin": {...}, ...}`) and nowhere else: a key that merely
    looks like one is not a pin. `None` and `{}` are **no pin**; everything else must be a pin the
    paper can honour, or it is a `PinShapeError` naming the key and the value.
    """
    if not isinstance(settings, Mapping):
        return None
    claimed = settings.get("pin")
    if claimed is None:
        return None
    if not isinstance(claimed, Mapping):
        raise PinShapeError("", claimed, "a pin is an object, or absent")
    if not claimed:
        return None
    unknown = sorted(set(claimed) - PIN_KEYS)
    if unknown:
        raise PinShapeError(unknown[0], claimed[unknown[0]], f"a pin has no key {unknown[0]!r}")
    lead = claimed.get("lead")
    listed = claimed.get("must_print")
    at = claimed.get("at")
    version = claimed.get("version")
    if lead is not None and (not isinstance(lead, str) or not lead.strip()):
        raise PinShapeError("lead", lead, "a pinned lead is an item id, as a string")
    if version is not None and (not isinstance(version, str) or not version.strip()):
        raise PinShapeError("version", version, "the version the reader saw is an item id")
    if at is not None and not isinstance(at, str):
        raise PinShapeError("at", at, "the edition is a string")
    wrong = isinstance(listed, (str, bytes)) or not isinstance(listed, Sequence)
    if listed is not None and wrong:
        raise PinShapeError("must_print", listed, "a pin's must_print is a list of item ids")
    for value in listed or ():
        if not isinstance(value, str) or not value.strip():
            raise PinShapeError("must_print", value, "every entry is an item id, as a string")
    if lead is None and at is None and version is None and not listed:
        return None
    ordered = tuple(dict.fromkeys(cast(str, row) for row in listed or ()))
    return Pin(lead=lead, must_print=ordered, version=version, at=(at or "").strip())


__all__ = ["PIN_KEYS", "Pin", "PinShapeError", "read_pin"]
