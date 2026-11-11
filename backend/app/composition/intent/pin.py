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
from dataclasses import dataclass, replace
from typing import Any, cast

from app.composition.intent.terms import Finding, Reason

#: The reason code every pin records. One code, so a reader can find every pin in a plan.
PIN_CODE = "pinned-by-owner"
#: The two things a pin decides. A pin that decides something else is not this pass's.
PIN_WHATS = frozenset({"lead", "must-print"})
#: The pin's own keys. One author of the shape: the settings validator asks `read_pin`, so a
#: setting and a plan cannot disagree about what a pin may say (`TASK-DK0326`).
PIN_KEYS = frozenset({"lead", "must_print", "version", "at"})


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
        self.story = {"id": value, "title": None, "source": None, **dict(story or {})}
        self.offered = dict(offered)
        where = self.story.get("title") or "a story this edition's material does not carry"
        source = self.story.get("source")
        super().__init__(
            f"the owner pinned {where!r}{f' from {source}' if source else ''}"
            f"{f' ({value})' if self.story.get('title') else ''} as {what} for edition {at!r}, "
            f"and the material offered {dict(offered)}: the pin is refused, not quietly dropped"
        )

    @property
    def params(self) -> dict[str, Any]:
        """The refusal as data, for a composer that records why it did not print this paper."""
        return {"pin": dict(self.pin), "story": dict(self.story), "offered": dict(self.offered)}


@dataclass(frozen=True)
class Pin:
    """One edition's exception: the story that leads, the stories that must print, and `at`.

    **A pin names the ITEM, not the version** (`TASK-DK0334`, the owner's ruling). A story that
    updates is still the story the reader wanted; `version` is what the reader *saw* when they
    pinned it, and a different current version is recorded as `pin.version-newer` and printed, not
    refused. There is no exact-version mode.
    """

    lead: str | None = None
    must_print: tuple[str, ...] = ()
    #: The version the reader saw when they pinned the lead, if the surface told us. Used only to
    #: state `pin.version-newer`; the id above is the item, and the item is what is honoured.
    version: str | None = None
    #: The edition this pin decided. The **composer** fills it (`number@date`), because a free
    #: string in a setting is not a compose attempt: `TASK-DK0334`.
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
        return {
            "lead": self.lead,
            "must_print": list(self.must_print),
            "version": self.version,
            "at": self.at,
        }


class PinShapeError(ValueError):
    """The setting carries something that looks like a pin and is not one (`TASK-DK0335`).

    **Absent is not malformed.** `None` or a deliberately empty object means "no pin"; anything
    else that names itself a pin and cannot be honoured is refused **at save**, naming the key and
    the value it was given. A typo must never quietly become "no pin", and an identifier is never
    coerced: `None` is not an item, and `7` is not one either.
    """

    def __init__(self, key: str, value: object, why: str) -> None:
        self.key = key
        self.value = value
        super().__init__(f"{f'pin.{key}' if key else 'pin'} is {value!r}: {why}")


def read_pin(settings: object) -> Pin | None:
    """The pin a paper's settings carry, or `None` when they carry none.

    The pin sits under its own key (`{"pin": {...}, ...}`) and nowhere else: a key that merely
    looks like one is not a pin. `None` and `{}` are **no pin**; everything else must be a pin this
    engine can honour, or it is a `PinShapeError` naming the key and the value.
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


def resolve(
    pin: Pin,
    *,
    ids: Sequence[str],
    item_ids: Sequence[str],
    stories: Mapping[str, Mapping[str, Any]] | None = None,
) -> tuple[Pin, Finding | None]:
    """The pin as this material can honour it, and the drift it states.

    A pin names the **item**, so it resolves to the version the pool holds now. When the reader
    pinned a version and a newer one is available, the pin is honoured and the difference is a
    record (`pin.version-newer {item, pinned, available}`) rather than a refusal: a story that
    updates is still the story the reader wanted (`TASK-DK0334`).
    """
    if pin.lead is None or pin.lead in ids:
        return pin, None
    index = next((i for i, ident in enumerate(item_ids) if ident == pin.lead), None)
    if index is None:
        return pin, None
    named = (stories or {}).get(ids[index]) or {}
    drift = (
        Finding(
            "pin.version-newer",
            {
                "item": pin.lead,
                "title": named.get("title"),
                "source": named.get("source"),
                "pinned": pin.version,
                "available": ids[index],
            },
        )
        if pin.version and pin.version != ids[index]
        else None
    )
    return replace(pin, lead=ids[index]), drift


def stories_of(items: Sequence[Mapping[str, Any]]) -> dict[str, Mapping[str, Any]]:
    """What a refusal can show a reader about a story: its title and its source, by material id."""
    return {
        str(row.get("id")): {
            "title": str(row.get("title") or ""),
            "source": str(row.get("source") or ""),
        }
        for row in items
    }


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


def named(pin: Pin | None) -> list[tuple[str, str]]:
    """What the pin named, in the order a refusal reads it: the lead first, then must-print."""
    if pin is None:
        return []
    listing: list[tuple[str, str]] = [("must-print", item) for item in pin.must_print]
    if pin.lead is not None:
        listing.insert(0, ("lead", pin.lead))
    return listing


def refuse_unplaced(
    pin: Pin | None,
    *,
    placed: Sequence[str],
    carried: Sequence[str],
    stories: Mapping[str, Mapping[str, Any]] | None = None,
) -> None:
    """Raise when the pin names a story this edition does not carry or the day placed nowhere.

    Two facts, and the refusal says which: the material does not carry the story at all, or the
    sequence placed it on no page. The sequence decides what the edition **contains**
    (`TASK-DK0347`), so a pin resolved against the whole material would name a story the paper
    never prints — and printing it anyway is a second author of the edition's contents. Both
    names, always: the pin, and the stories it could have offered instead.
    """
    for what, value in named(pin):
        if value in placed:
            continue
        raise PinRefused(
            what,
            value,
            pin.at if pin else "",
            (
                {"placed": list(placed)}
                if value in carried
                else {"items": list(carried), "why": "not-in-material"}
            ),
            (stories or {}).get(value),
        )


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
    for what, value in named(pin):
        if value in ranged:
            continue
        raise PinRefused(
            what,
            value,
            pin.at if pin else "",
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


def enforce(
    pin: Pin | None,
    *,
    ids: Sequence[str],
    printed_items: Sequence[int],
    pages: Sequence[Any],
    held: Sequence[Any],
    items: Sequence[Mapping[str, Any]],
) -> None:
    """Refuse here when a story the pin named is not on a page. One call, three names.

    The composer's own facts — which stories it placed, which pages carry ranges, which stories
    were held and why — are passed in rather than re-derived, so the refusal and the paper cannot
    disagree about what the material offered (`TASK-DK0326`, `TASK-DK0333`).
    """
    refuse_unprinted(
        pin,
        printed=[ids[index] for index in printed_items],
        ranged=frozenset(page.item for page in pages if page.ranges),
        held={str(row.item): row.as_dict() for row in held},
        stories=stories_of(items),
    )
