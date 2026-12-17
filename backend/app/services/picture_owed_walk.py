"""Which picture slots of a payload owe a measurement (ADR-0127, scout audit §9).

One walker over every slot a payload can print a picture from: the lead `image`, its
`image_extra_large`, every body image block, and a watch form's `next` rows (image and
banner). A picture with an address, no measured facts, not stated absent (`missing`, or a
file a run refused at the byte ceiling) is owed. An item with no picture owes nothing.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any


def _slots(payload: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    pictures: list[Mapping[str, Any]] = []
    for key in ("image", "image_extra_large"):
        value = payload.get(key)
        if isinstance(value, Mapping):
            pictures.append(value)
    body = payload.get("body")
    if isinstance(body, Sequence) and not isinstance(body, str):
        for block in body:
            if isinstance(block, Mapping) and block.get("kind") == "image":
                pictures.append(block)
    entries = payload.get("next")
    if isinstance(entries, Sequence) and not isinstance(entries, str):
        for row in entries:
            if not isinstance(row, Mapping):
                continue
            for key in ("image", "banner"):
                value = row.get(key)
                if isinstance(value, Mapping):
                    pictures.append(value)
    return pictures


def owed_addresses(payload: Mapping[str, Any] | None) -> list[str]:
    """Every address this payload owes a measurement for, in payload order, once each."""
    if not isinstance(payload, Mapping):
        return []
    addresses: list[str] = []
    for picture in _slots(payload):
        if isinstance(picture.get("picture_facts"), Mapping):
            continue
        if picture.get("missing") is True:
            continue
        if picture.get("unmeasured_reason") == "absent":
            continue
        # `refused` is owed again: the run would not spend the bytes, which is a decision about
        # cost, not a fact about the file, and the next run may hold a different budget.
        address = picture.get("url")
        if not isinstance(address, str) or not address.strip():
            continue
        form = picture.get("best_form")
        larger = form.get("url") if isinstance(form, Mapping) else None
        if isinstance(larger, str) and larger.strip():
            # A probed form is the address the page prints (`facts.pictures._best_form`), so it
            # is the one a measurement is owed for: the thumbnail's facts would not describe it.
            address = larger
        address = address.strip()
        if address not in addresses:
            addresses.append(address)
    return addresses


def owed_address(payload: Mapping[str, Any] | None) -> str | None:
    """The first address this payload owes a measurement for, or `None`."""
    addresses = owed_addresses(payload)
    return addresses[0] if addresses else None
