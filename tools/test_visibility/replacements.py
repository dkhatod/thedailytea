"""Declared replacement paths: a data edge row mapping a deleted old path to its live owner."""

from __future__ import annotations

from pathlib import Path

from . import config


def _pairs(root: Path) -> list[tuple[str, str]]:
    _, rows = config.data_edge_rows(root)
    pairs: list[tuple[str, str]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        new, old = row.get("glob"), row.get("replaces")
        if isinstance(new, str) and isinstance(old, str) and old and new:
            pairs.append((old, new))
    return pairs


def problems(root: Path) -> list[str]:
    """Shape defects for an optional replaces path on a data edge row."""
    found: list[str] = []
    _, rows = config.data_edge_rows(root)
    for index, row in enumerate(rows, 1):
        if not isinstance(row, dict) or "replaces" not in row:
            continue
        label = f"data edge row {index}"
        old = row["replaces"]
        new = str(row.get("glob", ""))
        if not isinstance(old, str) or not old.strip():
            found.append(f"{label} has a non-string or empty replaces")
        elif old == new:
            found.append(f"{label} replaces its own glob {new}")
        elif any(char in new for char in "*?["):
            found.append(f"{label} replaces requires an exact glob, not {new}")
    return found


def reconcile(
    root: Path, removed: list[str], renamed: list[tuple[str, str]]
) -> tuple[list[str], list[tuple[str, str]]]:
    """Map a declared replacement of a deleted path as a move; leave other deletions honest."""
    pairs = [(old, new) for old, new in _pairs(root) if old in removed]
    olds = {old for old, _ in pairs}
    return [path for path in removed if path not in olds], sorted({*renamed, *pairs})
