"""The story blurb predicate and its content digest, split out of page_end."""

from __future__ import annotations

import hashlib


def blurb_of(item: object, min_chars: int) -> str:
    """The story's own clean summary, when it is long enough to print (D170/D172).

    The facts layer already chose the one line a row prints (`facts.brief`, else `deck`), and
    cleaned the source's chrome out of it; a video with no deck falls back to its own first
    paragraph. A story with no such line of `min_chars` cannot bid: the band never slots in a
    headline with nothing under it (owner, D183's 'not ad-like' rule).
    """
    from ..makeup_row import echoes_title

    title = str(getattr(item, "title", "") or "")
    summary = (getattr(item, "brief", None) or getattr(item, "deck", None) or "").strip()
    if len(summary) >= min_chars and not echoes_title(summary, title):
        return summary
    for block in getattr(item, "body", ()):
        if getattr(block, "kind", "") != "paragraph":
            continue
        text = (getattr(block, "text", "") or "").strip()
        if len(text) >= min_chars and not echoes_title(text, title):
            return text
    return ""


BLURB_POLICY = 1


def _blurb_key(item: object, min_chars: int) -> bytes:
    """The content one blurb verdict depends on, as a digest.

    A verdict is a reading of the item's own material: its title, the brief-or-deck line the
    facts chose (brief first, deck second, exactly as `blurb_of` reads it), every paragraph in
    its own order, the style's `min_blurb_chars`, and the two policy numbers. A copied or
    re-measured item with the same version but other words therefore earns a different key.

    Each field is length-prefixed before it enters the digest. A `\\x00`-joined key would read
    `title="AA\\x00BB"` and `title="AA", brief="BB\\x00"` as one material, and one paragraph
    holding a break as the two the author wrote around it: two items, one verdict.
    """
    from ..makeup_row import TITLE_ECHO

    digest = hashlib.sha256()
    fields = [
        f"{BLURB_POLICY}:{TITLE_ECHO!r}",
        str(getattr(item, "title", "") or ""),
        (getattr(item, "brief", None) or getattr(item, "deck", None) or "").strip(),
    ]
    fields.extend(
        (getattr(block, "text", "") or "").strip()
        for block in getattr(item, "body", ())
        if getattr(block, "kind", "") == "paragraph"
    )
    for part in fields:
        encoded = part.encode()
        digest.update(len(encoded).to_bytes(8, "big"))
        digest.update(encoded)
    digest.update(min_chars.to_bytes(8, "big"))
    return digest.digest()
