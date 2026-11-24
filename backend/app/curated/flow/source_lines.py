"""The source name a remainder line prints, read only from the facts (ADR-0088 a10 §8).

A plan's `source_name` is the owner's label for a feed ('hnrss', 'feeds'); it locates the
source but never prints. A fact states the publisher's name or the literal URL domain, or
states that no name exists. One helper keeps every printed source line on that authority;
the entry's `source_id` stays the one identity used for grouping and for the critic.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.editorial import RundownMore
from app.curated.contracts.facts import ItemFacts


def printed_source_name(entry: RundownMore, facts: Mapping[str, ItemFacts]) -> str | None:
    """The name a remainder line prints for its source, or none when no name exists.

    `omitted` prints no source line at all: the paper does not invent a name from the
    owner's label. The facts state which rule supplied the name, so no other component
    needs to guess whether a value is a publisher, a domain or a slug.
    """
    return (
        group_source_name(
            [
                item
                for item in (facts.get(item_id) for item_id in entry.item_ids)
                if item is not None
            ]
        )
        or None
    )


def group_source_name(items: Sequence[ItemFacts]) -> str:
    """The one name a source's group of rows prints, or none when the facts state none.

    A group of rows speaks for one source, so it prints one name: the first name a source
    stated (or, after Facts-keep lands, the plugin's own label). A host is provenance, never
    a publisher: `domain` prints nothing here either (F1, owner decision of 23 November).
    The owner's label for the feed (`hnrss`, `feeds`) is never a printed name. Two rows of one
    source therefore cannot print two different names, and one source cannot open twice on a
    page.
    """
    for item in items:
        if item.source_name and item.source_name_kind not in ("omitted", "domain"):
            return item.source_name
    return ""
