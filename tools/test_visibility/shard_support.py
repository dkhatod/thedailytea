"""Shard report helpers shared by verify_shard and the backend aggregate merge step.

Split out of verify_shard.py for its recorded budget: the resume block stays the one resume
answer, and the shard manifest joins a shard's run dir, wall time and observed counts for the
backend aggregate merge step.
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.test_visibility import proc  # noqa: E402  # pyrefly: ignore[missing-import]

OBSERVE = ROOT / "tools" / "observe"


def resume_block(home: Path, run: str | None, *, cwd: Path) -> str:
    """`observe resume` for this shard, or the reason it cannot be measured."""
    argv = [sys.executable, str(OBSERVE), "resume", *([run] if run else [])]
    done = proc.run(argv, cwd=cwd, env=dict(os.environ, VISIBILITY_HOME=str(home)), timeout=120)
    if done.code == 2:
        detail = str(done.stderr).strip() or "the run could not be measured"
        return f"no resume possible: {detail}\n"
    return str(done.stdout)


def _summary(home: Path, run: str | None) -> dict[str, Any] | None:
    if not run:
        return None
    path = home / run / "summary.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _index(value: Any, path: Path) -> int:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    match = re.search(r"shard-(\d+)", path.name)
    return int(match.group(1)) if match else 0


def write_manifest(
    path: Path,
    *,
    files: Sequence[str],
    index: Any = None,
    run: str | None,
    wall_s: float,
    rc: int,
    killed: bool,
    home: Path,
) -> dict[str, Any]:
    """Write one shard's report manifest under its index (from SHARD_INDEX or filename)."""
    summary = _summary(home, run)
    manifest = {
        "schema": 1,
        "index": _index(index, path),
        "files": list(files),
        "run": run,
        "wall_s": round(wall_s, 3),
        "rc": rc,
        "killed": killed,
        "verdict": summary.get("verdict") if summary else None,
        "counts": summary.get("counts") if summary else None,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8")
    return manifest
