"""The source name a remainder line prints, read only from the facts (ADR-0088 a10 §8).

A plan's `source_name` is the owner's label for a feed ('hnrss', 'feeds'); it locates the
source but never prints. A fact states the publisher's name or the literal URL domain, or
states that no name exists. One helper keeps every printed source line on that authority;
the entry's `source_id` stays the one identity used for grouping and for the critic.
"""

from __future__ import annotations

from collections.abc import Mapping

from app.curated.contracts.editorial import RundownMore
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.facts import printed_source_name as stated_source_name


def printed_source_name(entry: RundownMore, facts: Mapping[str, ItemFacts]) -> str | None:
    """The name a remainder line prints for its source, or none when no name exists.

    `omitted` prints no source line at all: the paper does not invent a name from the
    owner's label. The facts state which rule supplied the name, so no other component
    needs to guess whether a value is a publisher, a domain or a slug.
    """
    for item_id in entry.item_ids:
        item = facts.get(item_id)
        if item is not None and (name := stated_source_name(item)):
            return name
    return None
