"""Conflict disposition for the manifest: whole-derived, line-pinned, or owner stop."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import derive_manifest  # noqa: E402  # pyrefly: ignore[missing-import]

MECHANICAL_CLASSES = frozenset({derive_manifest.TREE, derive_manifest.COMMIT_CLASS})
TRAIN_OWNED = frozenset({"STATE.md"})


def predicted_label(path: str) -> str:
    if path in TRAIN_OWNED:
        return " (train-owned)"
    owner = derive_manifest.owner_for(path)
    if owner is None:
        return " (NOT derived)"
    if owner.ownership_class in MECHANICAL_CLASSES:
        return " (derived)"
    if owner.ownership_class == derive_manifest.LINE:
        return " (line-owned: pinned lines only)"
    if owner.ownership_class == derive_manifest.CODEGEN:
        return " (codegen: wave materializer)"
    if owner.ownership_class == derive_manifest.SECTION:
        return f" (generated section: owner {owner.owner})"
    if owner.ownership_class == derive_manifest.HAND_CLASS:
        return f" (hand-owned: {owner.owner})"
    return " (NOT derived)"


def line_conflict_pinned(tree: Path, path: str) -> bool:
    target = tree / path
    if not target.is_file():
        return False
    try:
        text = target.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    return derive_manifest.conflict_text_is_pinned(path, text)


def conflict_disposition(tree: Path, path: str) -> tuple[str, str]:
    if path in TRAIN_OWNED:
        return "mechanical", "train-owned"
    owner = derive_manifest.owner_for(path)
    if owner is None:
        return "stop", "NOT derived"
    if owner.ownership_class in MECHANICAL_CLASSES:
        return "mechanical", owner.ownership_class
    if owner.ownership_class == derive_manifest.LINE:
        if line_conflict_pinned(tree, path):
            return "mechanical", "line pinned"
        return "stop", f"line hand content (owner {owner.owner})"
    if owner.ownership_class == derive_manifest.CODEGEN:
        return "stop", f"codegen (owner {owner.owner}; materialize through wave_materialize)"
    if owner.ownership_class == derive_manifest.SECTION:
        return "stop", f"section (owner {owner.owner}; regenerate with {owner.refresh})"
    if owner.ownership_class == derive_manifest.HAND_CLASS:
        return "stop", f"hand-owned (owner {owner.owner})"
    return "stop", "NOT derived"


def resolve_line_pinned(tree: Path, path: str) -> int:
    target = tree / path
    try:
        lines = target.read_text(encoding="utf-8").splitlines(keepends=True)
    except (OSError, UnicodeDecodeError):
        return 1
    out: list[str] = []
    mode = "normal"
    for line in lines:
        if line.startswith("<<<<<<<"):
            mode = "ours"
        elif line.startswith("|||||||"):
            mode = "base"
        elif line.startswith("======="):
            mode = "theirs"
        elif line.startswith(">>>>>>>"):
            mode = "normal"
        elif mode in ("normal", "ours"):
            out.append(line)
    if any(line.startswith(("<<<<<<<", "|||||||", "=======", ">>>>>>>")) for line in out):
        return 1
    target.write_text("".join(out), encoding="utf-8")
    return 0
