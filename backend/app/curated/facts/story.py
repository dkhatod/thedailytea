"""What a feed's story fetch came to, read from the item payload."""

from __future__ import annotations

from app.curated.contracts.facts import StoryFetch

_STORY_STATES = frozenset({"fetched", "robots", "paywall", "failed", "capped", "skipped"})


def story(payload: object) -> StoryFetch | None:
    """What the feed's story fetch came to, or `None` when it states nothing.

    A payload is not trusted: a state the contract does not carry, or a shape it cannot
    read, is a fact the record does not have, never a guessed one.
    """
    if not isinstance(payload, dict):
        return None
    raw = payload.get("story")
    if not isinstance(raw, dict) or raw.get("state") not in _STORY_STATES:
        return None
    url = raw.get("url")
    words = raw.get("words")
    return StoryFetch(
        state=raw["state"],
        url=url if isinstance(url, str) and url else None,
        words=words if isinstance(words, int) and not isinstance(words, bool) else None,
    )
