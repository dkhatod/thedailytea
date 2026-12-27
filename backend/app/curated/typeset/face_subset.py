"""Content-keyed woff2 subset cache for the edition's own Mincho.

The source face is a 3 MB woff2: reconstructing and subsetting it costs seconds, and the same
glyph set is struck again for the same edition (and for its tests). The cache key is the source
file's digest plus the codepoint set, so a changed source or glyph set is a new entry and a
refusal still validates its style, source and cmap on every call. The value is an immutable
bytes object; the returned face carries no shared mutable state.
"""

from __future__ import annotations

import hashlib
from collections import OrderedDict
from collections.abc import Iterable
from io import BytesIO
from pathlib import Path

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont

MAX_ENTRIES = 32
_CACHE: OrderedDict[tuple[str, tuple[int, ...]], bytes] = OrderedDict()


def source_digest(source: Path) -> str:
    """The bytes digest of the font a subset is struck from."""
    return hashlib.sha256(source.read_bytes()).hexdigest()


def subset_key(source: Path, codepoints: Iterable[int]) -> tuple[str, tuple[int, ...]]:
    """The cache key: source bytes digest and the sorted codepoint set."""
    return (source_digest(source), tuple(sorted({int(one) for one in codepoints})))


def subset_woff2(source: Path, codepoints: Iterable[int], *, font: TTFont | None = None) -> bytes:
    """One woff2 holding exactly the given codepoints of the source face, cached by content."""
    points = tuple(sorted({int(one) for one in codepoints}))
    key = subset_key(source, points)
    cached = _CACHE.get(key)
    if cached is not None:
        _CACHE.move_to_end(key)
        return cached
    face = font if font is not None else TTFont(source)
    options = Options(
        notdef_outline=True,
        recalc_timestamp=False,
        # why: keep outlines, advances, hints and names whole for the title face · D14
        hinting=True,
    )
    subsetter = Subsetter(options=options)
    subsetter.populate(unicodes=list(points))
    subsetter.subset(face)
    # why: content-addressed bytes carry no compile timestamp · D14
    face.recalcTimestamp = False
    buffer = BytesIO()
    face.flavor = "woff2"
    face.save(buffer)
    data = buffer.getvalue()
    _CACHE[key] = data
    while len(_CACHE) > MAX_ENTRIES:
        _CACHE.popitem(last=False)
    return data


def clear() -> None:
    """Forget every cached subset; the next cut recomputes from its source."""
    _CACHE.clear()


__all__ = ["MAX_ENTRIES", "clear", "source_digest", "subset_key", "subset_woff2"]
