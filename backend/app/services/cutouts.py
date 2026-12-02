"""A cut-out plate, served only where the server can prove which original it cut (ADR-0125).

A plan states a matte plate as `/cutouts/<digest>.webp`. The bytes live in a disposable derived
store (`services/cutout_store.py`) and the digest is a hash of a **public** picture's bytes — a
known cover's digest is guessable, so a digest is not a capability. This module is the authority:

1. the caller owns the item (a scoped read; another reader's item is not found);
2. the plate's sidecar states the model, the facts version, the sha256 of the bytes it read, and the
   sources those bytes were verified at, and that record **recomputes to the plate's own name**;
3. one of those sources is **exactly** an original picture the item stores (`image.url`,
   `image_extra_large.url`, `pictures[].url`), read as structured objects from the item's versions.

Any other answer is `LookupError` — the route turns it into the same 404 an unknown item gets, so
the endpoint cannot be used to probe for a digest, a picture or another reader.

The supported picture classes are named rather than assumed: an item's lead picture, its
extra-large sibling when the source states one, and the payload's own body pictures. A *rendition*
the composer prints but the item never stored is not an alias this module invents; a plate cut from
it is refused (and the page prints its picture uncut).
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Iterable, Mapping
from typing import Any

#: The two shapes a caller may state, and nothing else: the plan's own reference
#: (`/cutouts/<digest>.webp`) or the store's bare leaf (`<digest>.webp`). A host, a traversal or a
#: foreign prefix is refused by shape — keeping the leaf after the last slash let an external URL
#: carry a real authorised digest through, which is a boundary the store must not have.
_REFERENCE = re.compile(r"^(?:/cutouts/)?(?P<digest>[0-9a-f]{64})\.webp$")


class CutoutUnavailable(LookupError):
    """No such cut-out *for this reader*: the one refusal every failure becomes."""


def digest_of(name: str) -> str:
    """The digest a stated reference names, or `CutoutUnavailable` for anything else.

    Two shapes are stated, both literal: the plan's own reference (`/cutouts/<digest>.webp`) and the
    store's bare leaf (`<digest>.webp`, the helper's contract). Nothing else is a reference — no
    host, no traversal, no foreign prefix, no query, no other extension — because the shape is the
    first boundary and it must not depend on which pieces happen to look valid.
    """
    found = _REFERENCE.match(name or "")
    if found is None:
        raise CutoutUnavailable("not a cut-out reference")
    return found.group("digest")


def picture_urls(payloads: Iterable[Mapping[str, Any]]) -> frozenset[str]:
    """Every original picture address the stored payloads state, by explicit path.

    Paths, not a search: a url in an article's body, a caption or a summary is prose, and prose is
    not an authority for a derived asset. The three paths below are what the ingest plugins store
    as pictures; a source that adds a fourth adds it here, in one place, with its own test.
    """
    found: set[str] = set()
    for payload in payloads:
        for path in (
            ("image", "url"),
            ("image_extra_large", "url"),
        ):
            value = _at(payload, path)
            if value:
                found.add(value)
        pictures = payload.get("pictures")
        if isinstance(pictures, list):
            for one in pictures:
                value = _at(one, ("url",))
                if value:
                    found.add(value)
    return frozenset(found)


def _at(value: Any, path: tuple[str, ...]) -> str | None:
    """One nested string by path, or `None`: a malformed payload states nothing, never raises."""
    here: Any = value
    for key in path:
        if not isinstance(here, Mapping):
            return None
        here = here.get(key)
    return here if isinstance(here, str) and here else None


async def served_for(
    session: object, *, user_id: uuid.UUID, item_id: uuid.UUID, name: str
) -> bytes:
    """One reader's cut-out plate, or `CutoutUnavailable`.

    The scope is read before the store, for the picture route's own reason: a stored plate belongs
    to a picture, not to a reader, so answering from the store first would serve a plate to an item
    that never held it.
    """
    from app.repositories.pictures import PictureScopeRepo
    from app.services.cutout_store import CutoutStore, provenance

    digest = digest_of(name)
    payloads = await PictureScopeRepo(session, user_id=user_id).payloads(  # type: ignore[arg-type]
        item_id=item_id
    )
    if not payloads:
        raise CutoutUnavailable("no such item")
    allowed = picture_urls(payloads)
    if not allowed:
        raise CutoutUnavailable("the item states no picture")
    stored = CutoutStore.at().read(digest)
    if stored is None:
        raise CutoutUnavailable("no such plate")
    plate, fact = stored
    record = provenance(fact)
    if record is None or not record.states(digest):
        # A plate nobody can vouch for is not served: the record must recompute to its own name,
        # which is what proves the model and the bytes the plate claims (ADR-0125 decision 3).
        raise CutoutUnavailable("unprovenanced plate")
    if not allowed.intersection(record.sources):
        raise CutoutUnavailable("the source is not this item's picture")
    return plate


__all__ = ["CutoutUnavailable", "digest_of", "picture_urls", "served_for"]
