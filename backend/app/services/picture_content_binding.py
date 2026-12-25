"""The measured content digest of an address: the origin sidecar or the stored facts."""

from __future__ import annotations

from app.services.picture_bytes_store import stored_digest


def _is_digest(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(char in "0123456789abcdef" for char in value)
    )


def known_digest(url: str) -> str | None:
    """The SHA-256 digest measured for this address's bytes, or `None` when unknown."""
    try:
        digest = stored_digest(url)
    except OSError:
        digest = None
    if _is_digest(digest):
        return digest
    from app.services.picture_facts_store import PictureFactsStore

    try:
        stored = PictureFactsStore.at().read(url)
    except OSError:
        return None
    if stored is not None and _is_digest(stored.content_digest):
        return stored.content_digest
    return None


__all__ = ["known_digest"]
