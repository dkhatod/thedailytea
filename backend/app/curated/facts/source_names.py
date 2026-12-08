"""The publisher a printed line may name, from the day's own words (RULING-NEWS 1 Dec 2026).

A byline names a publication, never the owner's plumbing, and a stated name outranks a derived
one (D31, 1 December 2026): `facts.build._source_name` owns that order. This module states the
one reading that needs more than one item — **one publisher, one name**:

A feed states its title on some items and not others (the 1 Dec day: 23 The Verge items state
"The Verge", 29 state only their address), so the same paper printed "The Verge" and
"theverge.com" on one page. An address is one publisher, so a name one item of the day states
for an address is that address's name, and the derivation fills it for the items that state
nothing. `states_host` is the guard: a name belongs to an address only when it names part of it,
so an aggregator's masthead never becomes the name of the sites it links to.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any
from urllib.parse import urlsplit

#: The shortest word of a publisher's name that may name its address ("bbc" for bbc.co.uk).
#: Shorter words are articles: no publication is called "the".
NAME_WORD_MIN = 3


def host_of(address: str | None) -> str:
    """The address's host, folded and without `www.`; `""` when it names none."""
    if not isinstance(address, str) or "." not in address:
        return ""
    host = urlsplit(address).hostname if "//" in address else address
    if not host or "." not in host:
        return ""
    return host.casefold().removeprefix("www.")


def states_host(name: str, host: str) -> bool:
    """Whether a stated publisher's name names a part of the address it was stated on.

    "Ars Technica" names arstechnica.com ("technica"), "BBC News" names bbc.co.uk ("bbc"),
    and "Hacker News: Front Page" names nothing in jespino.github.io: that name is the
    aggregator's, and the story's publisher is the address's.
    """
    if not name or not host:
        return False
    labels = [label for label in host.split(".") if label]
    words = ["".join(char for char in word.casefold() if char.isalnum()) for word in name.split()]
    return any(
        len(word) >= NAME_WORD_MIN and any(word in label for label in labels) for word in words
    )


def names_by_host(versions: Iterable[Any]) -> dict[str, str]:
    """One stated name per address on this day, from any item that states one.

    An item's own stated name is the best evidence a page can have, and an address is one
    publisher: a day that states "The Verge" for one theverge.com link states it for all of
    them. The first statement wins, so the record is stable however the items are ordered.
    """
    names: dict[str, str] = {}
    for version in versions:
        payload = getattr(version, "payload", None)
        if not isinstance(payload, Mapping):
            continue
        stated = payload.get("source_name")
        if not isinstance(stated, str) or not stated.strip():
            continue
        host = host_of(getattr(version, "url", None) or payload.get("url"))
        if not host or not states_host(stated, host):
            continue
        names.setdefault(host, " ".join(stated.split()))
    return names
