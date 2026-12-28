"""Bounded content caches for the native Mincho: source digest, cmap and struck faces.

A warm face call stats its source instead of reading 3 MB and opening a TTFont. A changed
stat re-hashes the file; the content digest keys the cmap and result caches, so changed bytes
are a new entry and stale values are never returned. Values are immutable and the LRUs small.
"""

from __future__ import annotations

import base64
import hashlib
from collections import OrderedDict
from collections.abc import Iterable
from pathlib import Path
from typing import NamedTuple

from app.curated.contracts.page_plan import NativeFace

MAX_SOURCES = 4
MAX_FACES = 32


class Source(NamedTuple):
    """One source file's stat identity, bytes digest and validated cmap codepoints."""

    stamp: tuple[int, int, int, int, int]
    digest: str
    drawn: frozenset[int] | None


_SOURCES: OrderedDict[Path, Source] = OrderedDict()
_FACES: OrderedDict[tuple[str, str, str, str], NativeFace] = OrderedDict()


def _stamp(source: Path) -> tuple[int, int, int, int, int]:
    st = source.stat()
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def _digest(source: Path) -> str:
    return hashlib.sha256(source.read_bytes()).hexdigest()


def source_state(source: Path) -> Source:
    """The source's cached state, re-hashing and re-reading after a stat change."""
    stamp = _stamp(source)
    cached = _SOURCES.get(source)
    if cached is not None and cached.stamp == stamp:
        _SOURCES.move_to_end(source)
        return cached
    state = Source(stamp, _digest(source), None)
    _SOURCES[source] = state
    while len(_SOURCES) > MAX_SOURCES:
        _SOURCES.popitem(last=False)
    return state


def source_digest(source: Path) -> str:
    """The source bytes digest, reused until the file's stat identity changes."""
    return source_state(source).digest


def remember_drawn(source: Path, state: Source, drawn: Iterable[int]) -> None:
    """Record the codepoints this source's current digest draws."""
    _SOURCES[source] = state._replace(drawn=frozenset(drawn))
    _SOURCES.move_to_end(source)


def cached_face(key: tuple[str, str, str, str]) -> NativeFace | None:
    """The immutable face cached under this source digest, scope, base and glyph set."""
    face = _FACES.get(key)
    if face is not None:
        _FACES.move_to_end(key)
    return face


def struck_face(key: tuple[str, str, str, str], base: str, glyphs: str, data: bytes) -> NativeFace:
    """Build and cache the content-addressed face for one glyph set."""
    digest = hashlib.sha256(glyphs.encode("utf-8")).hexdigest()[:12]
    face = NativeFace(
        hash=digest,
        family=f"curated-native-{digest}",
        base=base,
        glyphs=glyphs,
        bytes=len(data),
        woff2_b64=base64.b64encode(data).decode("ascii"),
    )
    _FACES[key] = face
    while len(_FACES) > MAX_FACES:
        _FACES.popitem(last=False)
    return face.model_copy()


def clear() -> None:
    """Forget every cached source state and struck face."""
    _SOURCES.clear()
    _FACES.clear()


__all__ = [
    "MAX_FACES",
    "MAX_SOURCES",
    "Source",
    "cached_face",
    "clear",
    "remember_drawn",
    "source_digest",
    "source_state",
    "struck_face",
]
