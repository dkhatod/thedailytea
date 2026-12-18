"""Honest reasons the private `harness-local/` material is absent, or None when it is here.

`harness-local/` is untracked, so a fresh clone has no corpus and no showcase definitions. Each
helper names the path it needs; a test guarded by one skips with that measured reason and still
runs wherever the material exists.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[3]


def missing_file(path: Path) -> str | None:
    """The measured reason `path` is absent, or None when it is a file."""
    if path.is_file():
        return None
    return f"the private material is not here ({path.relative_to(REPO)})"


def missing_day(page_png: Any, day: str) -> str | None:
    """The reason the reader cannot resolve this corpus day, or None when it can."""
    corpus = page_png.CORPUS
    if not corpus.is_dir():
        return f"the private corpus is not here ({corpus.relative_to(REPO)})"
    try:
        page_png.resolve_day(day)
    except SystemExit as exc:
        if "no day named" not in str(exc):
            raise
        return f"the corpus has no day {day!r} in {corpus.relative_to(REPO)}"
    return None


def missing_showcase(showcases: Path, corpus: Path) -> str | None:
    """The reason a showcase definition or its corpus day is absent, or None when both are here."""
    for name in ("cover-a.json", "cover-duotone.json", "atelier.json"):
        definition = showcases / name
        if not definition.is_file():
            return f"the showcase definition is not here ({definition.relative_to(REPO)})"
        base = json.loads(definition.read_text()).get("base")
        day = corpus / "measured" / f"{base}.json"
        if base and not day.is_file():
            return f"the showcase corpus day is not here ({day.relative_to(REPO)})"
    return None
