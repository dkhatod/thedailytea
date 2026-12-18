"""Honest reasons the private `harness-local/` material is absent, or None when it is here.

`harness-local/` is untracked, so a fresh clone has no corpus and no showcase definitions. Each
helper names the path it needs; a test guarded by one skips with that measured reason and still
runs wherever the material exists. The warmed picture cache
(`harness-local/cache/edition-reel-pictures`) is material too: a worktree handed the corpus but
not the cache is a partial-material worktree, and its shots red ENOENT instead of skipping
(review fresh-clone-corpus-red-1, followup 2).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]


def _shown(path: Path) -> str:
    """`path` relative to the repo when it is inside it, else as given (a scratch copy anyway)."""
    try:
        return str(path.relative_to(REPO))
    except ValueError:
        return str(path)


def missing_file(path: Path) -> str | None:
    """The measured reason `path` is absent, or None when it is a file."""
    if path.is_file():
        return None
    return f"the private material is not here ({_shown(path)})"


def missing_cache(cache: Path) -> str | None:
    """The reason the warmed picture cache is absent, or None when it is a directory.

    The reader draws pictures out of this cache; its absence is missing material, not a broken
    reader, so the caller skips with the path named.
    """
    if cache.is_dir():
        return None
    return f"the picture cache is not here ({_shown(cache)})"


def missing_day(page_png: Any, day: str) -> str | None:
    """The reason the reader cannot resolve this corpus day, or None when it can."""
    corpus = page_png.CORPUS
    if not corpus.is_dir():
        return f"the private corpus is not here ({_shown(corpus)})"
    try:
        page_png.resolve_day(day)
    except SystemExit as exc:
        if "no day named" not in str(exc):
            raise
        return f"the corpus has no day {day!r} in {_shown(corpus)}"
    return missing_cache(page_png.PICTURE_CACHE)


def missing_showcase(showcases: Path, corpus: Path) -> str | None:
    """The reason a showcase definition, its corpus day or the picture cache is absent, None if all
    are here."""
    for name in ("cover-a.json", "cover-duotone.json", "atelier.json"):
        definition = showcases / name
        if not definition.is_file():
            return f"the showcase definition is not here ({_shown(definition)})"
        base = json.loads(definition.read_text()).get("base")
        day = corpus / "measured" / f"{base}.json"
        if base and not day.is_file():
            return f"the showcase corpus day is not here ({_shown(day)})"
    # The picture cache lives beside the corpus under `harness-local/` (page_png.CORPUS and
    # page_png.PICTURE_CACHE); the showcase reader draws pages from it too.
    return missing_cache(corpus.parent / "cache" / "edition-reel-pictures")
