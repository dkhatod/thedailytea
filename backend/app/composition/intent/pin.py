"""The pin: this edition's exception, decided by the owner and remembered.

A **setting** is a rule for every edition; a **pin** is *this* edition's exception, remembered so
an archive re-renders the same paper (TASK-DK0301 §"The pin", approved by the owner). It decides
two things this pass: **which story leads**, and **which stories must print**.

Four rules, and each one is a defect this module exists to prevent:

* **The pin is the documented authority.** The material and the sequence may both name the lead;
  when the owner pinned one, the pin wins, and the record says so instead of pretending the
  material chose it (`Lead.reason`).
* **A sequence may not override a pin.** The displaced answer is recorded beside the pin, never
  silently dropped.
* **A pin that cannot be honoured refuses with both names** — the pin, and what the material
  offered. A quiet fallback to "the material decided" is the silent omission this exists to stop.
* **No pin, no record.** An absent pin changes nothing and claims nothing.

`at` names the edition the owner pinned, as the owner wrote it. It travels into the record, so a
frozen plan states which paper the pin decided without reading the setting again.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from app.composition.intent.terms import Reason

#: The reason code every pin records. One code, so a reader can find every pin in a plan.
PIN_CODE = "pinned-by-owner"
#: The two things a pin decides. A pin that decides something else is not this pass's.
PIN_WHATS = frozenset({"lead", "must-print"})
#: The pin's own keys. One author of the shape: the settings validator asks `read_pin`, so a
#: setting and a plan cannot disagree about what a pin may say (`TASK-DK0326`).
PIN_KEYS = frozenset({"lead", "must_print", "at"})


class PinRefused(ValueError):
    """The pin cannot be honoured. Three names in `params`: the pin, the story, and the offer.

    `story` carries what a reader can act on — the title and the source beside the id — because a
    refusal a person cannot read is a refusal they cannot fix (`TASK-DK0333`). A story the material
    does not carry has an id and nothing else, and says so rather than inventing a title.
    """

    def __init__(
        self,
        what: str,
        value: str,
        at: str,
        offered: Mapping[str, Any],
        story: Mapping[str, Any] | None = None,
    ) -> None:
        self.pin = {"what": what, "value": value, "at": at}
        self.story = {"id": value, **dict(story or {})}
        self.offered = dict(offered)
        where = self.story.get("title") or value
        source = self.story.get("source")
        super().__init__(
            f"the owner pinned {where!r}{f' from {source}' if source else ''} as {what} for "
            f"edition {at!r}, and the material offered {dict(offered)}: the pin is refused, not "
            "quietly dropped"
        )

    @property
    def params(self) -> dict[str, Any]:
        """The refusal as data, for a composer that records why it did not print this paper."""
        return {"pin": dict(self.pin), "story": dict(self.story), "offered": dict(self.offered)}


@dataclass(frozen=True)
class Pin:
    """One edition's exception: the story that leads, the stories that must print, and `at`."""

    lead: str | None = None
    must_print: tuple[str, ...] = ()
    #: The edition the owner pinned, as the owner named it. Required: a record with no edition
    #: cannot be replayed by an archive, and that is the whole point of remembering a pin.
    at: str = ""

    def record(self, what: str, value: str) -> Reason:
        """The pin as the reason on the field it decided: `{kind, code, params}`."""
        return Reason("owner", PIN_CODE, {"what": what, "value": value, "at": self.at})

    def names(self, item: str) -> str | None:
        """Which thing this pin decided about `item`: `"lead"`, `"must-print"` or nothing."""
        if self.lead == item:
            return "lead"
        return "must-print" if item in self.must_print else None

    def as_dict(self) -> dict[str, Any]:
        return {"lead": self.lead, "must_print": list(self.must_print), "at": self.at}


def read_pin(settings: object) -> Pin | None:
    """The pin a paper's settings carry, or `None` when they carry none.

    The pin sits under its own key (`{"pin": {...}, ...}`) and nowhere else: a key that merely
    looks like one is not a pin, because a pin is never inferred. An absent, empty or non-mapping
    pin is **no pin**: nothing is decided, and nothing is recorded. A pin with no `at` is refused
    at the door (`ValueError`), because a record with no edition cannot be replayed.
    """
    if not isinstance(settings, Mapping):
        return None
    claimed = settings.get("pin")
    if not isinstance(claimed, Mapping):
        return None
    raw = claimed
    lead = raw.get("lead")
    listed = raw.get("must_print") or ()
    at = raw.get("at")
    if lead is None and not listed and at is None:
        return None
    if not isinstance(at, str) or not at.strip():
        # A record with no edition cannot be replayed, which is the whole reason `at` exists.
        raise ValueError("a pin must name the edition it is for (`at`)")
    unknown = sorted(set(claimed) - PIN_KEYS)
    if unknown:
        raise ValueError(f"a pin says {sorted(PIN_KEYS)}, not {unknown}")
    if lead is not None and not isinstance(lead, str):
        raise ValueError("a pinned lead is an item id (`lead: <item>`)")
    if isinstance(listed, (str, bytes)) or not isinstance(listed, Sequence):
        raise ValueError("a pin's `must_print` is a list of item ids")
    ordered = tuple(dict.fromkeys(str(row) for row in listed))
    return Pin(lead=lead, must_print=ordered, at=at.strip())


def pinned_lead(
    ids: Sequence[str], *, pin: Pin, stories: Mapping[str, Mapping[str, Any]] | None = None
) -> str | None:
    """The item the pin names as lead, refused by name when the material does not carry it."""
    if pin.lead is None:
        return None
    if pin.lead not in ids:
        raise PinRefused(
            "lead",
            pin.lead,
            pin.at,
            {"items": list(ids), "why": "not-in-material"},
            (stories or {}).get(pin.lead),
        )
    return pin.lead


def order(ranked: Sequence[int], *, pin: Pin | None, ids: Sequence[str]) -> list[int]:
    """The placement order: the lead, then the pinned stories in the owner's order, then the rest.

    A must-print story placed after everything else is a story that gets what is left, which is
    the same defect as holding it. Reserve first, then let the material fill.
    """
    if pin is None or not pin.must_print:
        return list(ranked)
    first, *rest = ranked
    reserved = [index for item in pin.must_print for index in rest if ids[index] == item]
    return [first, *reserved, *(index for index in rest if index not in reserved)]


def refuse_unprinted(
    pin: Pin | None,
    *,
    printed: Sequence[str],
    ranged: frozenset[str],
    held: Mapping[str, Any],
    stories: Mapping[str, Mapping[str, Any]] | None = None,
) -> None:
    """Raise when a pinned story is not on a page. Both names: the pin, and what was offered.

    `printed` is every story the edition prints, in page order; `ranged` is the stories that print
    with a page range — a story with no range is in the ledger and not on the paper. `held` is the
    record a story earned instead of pages. A pin honoured by silence is not honoured.
    """
    if pin is None:
        return
    named: list[tuple[str, str]] = [("must-print", item) for item in pin.must_print]
    if pin.lead is not None:
        named.insert(0, ("lead", pin.lead))
    for what, value in named:
        if value in ranged:
            continue
        raise PinRefused(
            what,
            value,
            pin.at,
            {"printed": list(printed), "held": dict(held.get(value) or {})},
            (stories or {}).get(value),
        )


def page_pins(pages: Sequence[Any], *, pin: Pin | None) -> tuple[Any, ...]:
    """The pin, recorded on the page that prints the story it decided prints.

    The record is bound to the field it decided — this page carries this story — rather than
    asserted beside it. An edition with no pin keeps its pages as they are, byte for byte.
    """
    if pin is None or not pin.must_print:
        return tuple(pages)
    from dataclasses import replace  # local: this module holds no other editing of a page

    marked: dict[str, Reason] = {item: pin.record("must-print", item) for item in pin.must_print}
    return tuple(
        replace(page, pins=(marked[page.item],))
        if page.opens and page.item in marked and page.ranges
        else page
        for page in pages
    )
