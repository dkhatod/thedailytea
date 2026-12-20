from __future__ import annotations

from pathlib import Path
from typing import Any


def run_seen(peeked: str, digest: str, existing: set[str], index: dict[str, Any]) -> bool:
    if peeked in existing:
        return index.get(peeked) == digest
    pruned = index.get("_pruned")
    return isinstance(pruned, dict) and pruned.get(peeked) == digest


def remember_pruned(index: dict[str, Any], candidates: set[str], root: Path) -> dict[str, Any]:
    kept = index.get("_pruned")
    pruned = dict(kept) if isinstance(kept, dict) else {}
    for run_id in candidates:
        fingerprint = index.pop(run_id, None)
        if isinstance(fingerprint, str) and (root / run_id).is_dir():
            pruned[run_id] = fingerprint
    pruned = {rid: fp for rid, fp in pruned.items() if (root / rid).is_dir()}
    if pruned:
        index["_pruned"] = pruned
    else:
        index.pop("_pruned", None)
    return index
