"""Which source bytes a picture address is known to hold: the facts or origin digest."""

from __future__ import annotations

from app.services.picture_bytes_store import stored_digest


def is_digest(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(char in "0123456789abcdef" for char in value)
    )


def known_digest(url: str) -> str | None:
    """The source content digest already held for this address, when one is stored."""
    try:
        digest = stored_digest(url)
    except OSError:
        digest = None
    if is_digest(digest):
        return digest
    from app.services.picture_facts_store import PictureFactsStore

    try:
        stored = PictureFactsStore.at().read(url)
    except OSError:
        return None
    if stored is not None and is_digest(stored.content_digest):
        return stored.content_digest
    return None


__all__ = ["is_digest", "known_digest"]
