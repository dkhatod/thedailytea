"""Resolve a cited file and symbol against a checkout's Python sources."""

from __future__ import annotations

import re
from pathlib import Path

SOURCES = (
    "backend/app/curated/",
    "backend/app/",
    "backend/",
    "scripts/",
    "harness/",
    "frontend/src/",
)


def defines(text: str, symbol: str) -> bool:
    """Is the symbol *there*, or only talked about?

    A file that mentions `forget` in prose while the method lives next door is exactly the split
    this sweep is for, so the name has to sit where code puts a name: after `def`/`class`/`type`,
    or at the start of a line as a constant, a re-export (`MAX as MAX`) or an alias.
    """
    name = re.escape(symbol.split(".")[-1])
    return bool(
        re.search(rf"(?m)^\s*(?:async\s+)?(?:def|class|type)\s+{name}\b", text)
        or re.search(rf"(?m)^\s*{name}\b", text)
    )


def resolve(
    root: Path, index: dict[str, list[Path]], cited: str, symbol: str | None = None
) -> tuple[Path | None, str]:
    """The file a citation names, or the finding when it names none or several."""
    direct = root / cited
    if direct.is_file():
        return direct, ""
    for source in SOURCES:
        written = root / source / cited
        if written.is_file():
            return written, ""
    named = index.get(Path(cited).name, [])
    if not named:
        return None, "missing file"
    if len(named) > 1:
        if symbol is not None:
            defining = [
                path
                for path in named
                if defines((root / path).read_text(encoding="utf-8", errors="replace"), symbol)
            ]
            if len(defining) == 1:
                return root / defining[0], ""
        return None, "ambiguous file"
    return root / named[0], ""
