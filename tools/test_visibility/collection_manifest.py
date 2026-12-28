"""Read and write the pytest collection manifest the selector uses as its universe."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def collection_nodeids(manifest: str | Path) -> set[str]:
    """Nodeids from a collection manifest JSON (`{"nodeids": [...]}`), or an empty set."""
    try:
        document = json.loads(Path(manifest).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    raw = document.get("nodeids") if isinstance(document, dict) else None
    return {str(node) for node in raw or [] if isinstance(node, str) and node}


def write_collection_manifest(
    root: Path,
    run: Any,
    python: str,
    target: Path,
    paths: Sequence[str],
) -> bool:
    """Write collected suite nodeids to ``target``; false when collection measured nothing."""
    present = [path for path in paths if (root / path).is_dir()]
    if not present:
        return False
    ran = run((python, "-m", "pytest", "--collect-only", "-q", *present), cwd=root, timeout=600)
    raw = getattr(ran, "stdout", "")
    text = raw if isinstance(raw, str) else ""
    nodeids = [
        line.strip()
        for line in text.splitlines()
        if "::" in line and not line.startswith(("=", "_", " "))
    ]
    if ran.code != 0 or not nodeids:
        return False
    target.write_text(
        json.dumps({"roots": present, "nodeids": nodeids, "at": datetime.now(UTC).isoformat()}),
        encoding="utf-8",
    )
    return True
