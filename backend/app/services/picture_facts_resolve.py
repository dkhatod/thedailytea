"""A payload that states a picture, given the facts its address already measured (ADR-0127).

The pool is append-only, so a version measured under a spent allowance carries no `picture_facts`
and never will. The fact belongs to the picture's address, not to that row, so this service fills
it in on the way to the facts builder: the payload stays exactly what the source said, and the
paper still prints a measured picture.

This is the one place the curated layer's purity is kept: the builder still reads a payload and
nothing else, and the derived store is read here, in a service.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from typing import Any

from app.services.picture_facts_store import FACTS_VERSION, PictureFactsStore

#: The payload paths that state a picture this engine can print (`cutouts.picture_urls` reads
#: the same three; a source that adds a fourth adds it in both places).
_PATHS: tuple[tuple[str, ...], ...] = (("image",), ("image_extra_large",))


def _addresses(picture: Mapping[str, Any]) -> tuple[str, ...]:
    """Every address this picture record names: the payload's own, then the probed larger form."""
    found: list[str] = []
    for key in ("url",):
        value = picture.get(key)
        if isinstance(value, str) and value.strip():
            found.append(value.strip())
    form = picture.get("best_form")
    if isinstance(form, Mapping):
        value = form.get("url")
        if isinstance(value, str) and value.strip():
            found.append(value.strip())
    return tuple(found)


def _frozen_expectation(addresses: tuple[str, ...], frozen: Mapping[str, str]) -> str | None:
    for address in addresses:
        expected = frozen.get(hashlib.sha256(address.encode("utf-8")).hexdigest())
        if expected:
            return expected
    return None


def _filled(
    picture: Any, store: PictureFactsStore, frozen: Mapping[str, str] | None = None
) -> dict[str, Any] | None:
    """The picture with its address's facts, or `None` when there is nothing to add."""
    if not isinstance(picture, Mapping) or isinstance(picture.get("picture_facts"), dict):
        return None
    addresses = _addresses(picture)
    expected = _frozen_expectation(addresses, frozen) if frozen is not None else None
    if frozen is not None and expected is None:
        return None
    for address in addresses:
        stored = store.read(address)
        # A record in an older facts shape is re-measured, never filled in
        # as if current (slice F10): bumping FACTS_VERSION must change
        # behaviour, which it cannot if readers ignore the stamp.
        if stored is None or stored.facts_version != FACTS_VERSION:
            continue
        if frozen is not None and stored.content_digest != expected:
            continue
        facts = dict(stored.facts)
        if stored.content_digest and not facts.get("content_hash"):
            facts["content_hash"] = stored.content_digest
        return {**picture, "picture_facts": facts}
    return None


def with_stored_facts(
    payload: Mapping[str, Any],
    store: PictureFactsStore | None = None,
    *,
    frozen: Mapping[str, str] | None = None,
) -> dict:
    """The payload with every unmeasured picture's facts filled in, or the payload itself.

    A payload that states no picture, or whose every picture already carries its facts, comes
    back as the same values with no copy: the common case costs one `isinstance` per picture.
    With `frozen` (address -> content digest), only a recipe-frozen measured fact is filled.
    """
    facts_store = store or PictureFactsStore.at()
    changed = False
    updated = dict(payload)
    for path in _PATHS:
        picture = updated.get(path[0])
        filled = _filled(picture, facts_store, frozen)
        if filled is not None:
            updated[path[0]] = filled
            changed = True
    body = updated.get("body")
    if isinstance(body, list):
        blocks: list[Any] = []
        for block in body:
            filled = (
                _filled(block, facts_store, frozen)
                if isinstance(block, Mapping) and block.get("kind") == "image"
                else None
            )
            if filled is not None:
                blocks.append(filled)
                changed = True
            else:
                blocks.append(block)
        if changed:
            updated["body"] = blocks
    return updated if changed else dict(payload)


__all__ = ["with_stored_facts"]
