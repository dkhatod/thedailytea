"""A Substack post: one author, one body, one summary, one picture."""

from __future__ import annotations

from app.curated.facts.adapters.feed import feed_draft
from app.curated.facts.adapter_types import Draft, StoredVersion
from app.curated.facts.values import mapping

#: The plugin whose posts Substack's archive classifies (ADR-0070).
PLUGIN = "substack"


def draft(version: StoredVersion) -> Draft:
    """A Substack post, whose own archive says whether the body is the whole post.

    A post with no classification has no Substack paywall (the feed was not
    Substack's, or the source has no archive), and prints as it always did
    (`app.core.paywall`: absent means "this type has no paywall").
    """
    return feed_draft(version, whole=_whole(version.payload))


def _whole(payload: object) -> bool | None:
    """Whether the stored text is the whole post, by the source's own word."""
    claim = mapping(mapping(payload).get("paywall"))
    if not claim:
        return None
    return claim.get("body") == "full"
