"""Who engine, service and frontend source name: the pack owner's vocabulary scan."""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path


def core_files(root: Path) -> list[Path]:
    found: list[Path] = []
    for base in (root / "backend" / "app" / "curated", root / "backend" / "app" / "services"):
        if base.is_dir():
            found.extend(path for path in sorted(base.rglob("*.py")) if "packs" not in path.parts)
    return found


def frontend_files(root: Path) -> list[Path]:
    base = root / "frontend" / "src"
    if not base.is_dir():
        return []
    suffixes = {".ts", ".js", ".mjs", ".svelte", ".css"}
    return [path for path in sorted(base.rglob("*")) if path.suffix in suffixes]


def mentioning(files: Sequence[Path], names: Sequence[str]) -> list[tuple[Path, int, str]]:
    if not names:
        return []
    pattern = re.compile(r"['\"](?:" + "|".join(re.escape(one) for one in names) + r")['\"]")
    found: list[tuple[Path, int, str]] = []
    for path in files:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        for number, line in enumerate(lines, start=1):
            if pattern.search(line):
                found.append((path, number, line.strip()))
    return found
