"""The publisher a printed line may name, from the day's own words (RULING-NEWS 1 Dec 2026).

A byline names a publication, never the owner's plumbing. `facts.build._source_name` decides
which name an item states; two defects survive that decision on a real day:

- **one publisher, two names.** A feed states its title on some items and not others (the
  1 Dec day: 23 The Verge items state "The Verge", 29 state only their address), so the same
  paper prints "The Verge" and "theverge.com" on one page.
- **an aggregator's name as the byline.** Hacker News' feed states "Hacker News: Front Page"
  on every item, and the story it links to is Wired's. The aggregator is a *via*, not the
  author, and its submitter is not the writer.

Both are facts of the day, not of one item: a name one item states for an address is the
name of that address, and a name that names no part of the address belongs to whoever
published the feed, not the story. This module states those two readings once.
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
