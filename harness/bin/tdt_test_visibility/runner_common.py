"""Small helpers shared by the runner-specific CLI modules."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .common import digest_file


def input_path(pairs: list[str], name: str, cwd: Path) -> Path | None:
    """Resolve a `--input NAME=PATH` pair against the caller's working dir."""
    for pair in pairs:
        key, separator, raw = pair.partition("=")
        if separator and key == name:
            path = Path(raw)
            return path if path.is_absolute() else cwd / path
    return None


def native_entry(run_path: Path, relative: str, role: str) -> dict[str, Any] | None:
    """Describe a native artifact only when it is actually on disk."""
    path = run_path / relative
    if not path.is_file():
        return None
    return {"path": relative, "role": role, "sha256": digest_file(path)}
