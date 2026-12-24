"""Who engine, service and frontend source name: the pack owner's vocabulary scan."""

from __future__ import annotations

import json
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


def base_vocabulary(style_dir: Path) -> frozenset[str]:
    """Every string key or value the base style rows already state."""
    if not style_dir.is_dir():
        return frozenset()
    found: set[str] = set()

    def walk(value: object) -> None:
        if isinstance(value, str):
            found.add(value)
        elif isinstance(value, dict):
            for key, item in value.items():
                found.add(key)
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    for path in sorted(style_dir.glob("*.json")):
        try:
            walk(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return frozenset(found)


def mentioning(
    files: Sequence[Path], names: Sequence[str], *, ignore: frozenset[str] = frozenset()
) -> list[tuple[Path, int, str]]:
    active = [name for name in names if name not in ignore]
    if not active:
        return []
    pattern = re.compile(r"['\"](?:" + "|".join(re.escape(one) for one in active) + r")['\"]")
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
