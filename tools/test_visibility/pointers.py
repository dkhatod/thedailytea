"""Where a run publishes itself: stage pointers, retention roots, and the caller's run-id file.

Split out of `run_core.py` so one module owns "who can find this run" and `run_core` keeps the
execution lifecycle. Two products:

- **`last/<stage>.json`** — the newest run for a stage, beside `CURRENT`; `protected_run_paths`
  reads every pointer so retention cannot delete a run a pointer still names.
- **`TDTOBS_RUN_ID_OUT`** — a caller-chosen file the run writes its own `run_id` to at start
  (`publish_run_id`). A caller that starts `observe run` as a child (the `verify-changed` gate,
  through `make tests` / `make verify-fast`) cannot read a shared stage pointer without racing
  another lane on the same `VISIBILITY_HOME`; a private file is exact and race-free, the same
  reason `MEMGUARD_RECEIPT` is caller-chosen. Best-effort: a broken path never fails a run.
"""

from __future__ import annotations

import json
import os
import re
from contextlib import suppress
from pathlib import Path
from typing import Any

from .common import RUN_DIR_NAME, write_json

#: The runs root's one-entry-per-stage pointers: `<root>/last/<stage>.json`.
LAST_DIR = "last"

#: The caller's run-id sink: `observe run` writes `{"schema": 1, "run": <run_id>}` here at start.
RUN_ID_OUT_ENV = "TDTOBS_RUN_ID_OUT"


def last_pointer_path(root: Path, stage: str) -> Path:
    """Map a stage name to one stable pointer without allowing path escape."""
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", stage)
    return root / LAST_DIR / f"{safe or 'unknown'}.json"


def write_last_pointer(
    root: Path,
    stage: str,
    *,
    run_id: str,
    verdict: str,
    rc: int | None,
    started_utc: str,
    ended_utc: str | None,
    run_path: Path,
    native_path: Path,
) -> dict[str, Any]:
    """Publish the newest run for a stage; never rewrite an older run dir."""
    pointer = {
        "schema": 1,
        "stage": stage,
        "run": run_id,
        "verdict": verdict,
        "rc": rc,
        "started_utc": started_utc,
        "ended_utc": ended_utc,
        "summary_path": str(run_path / "summary.json"),
        "native_junit_path": str(native_path),
    }
    path = last_pointer_path(root, stage)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, pointer)
    return pointer


def publish_run_id(run_id: str) -> None:
    """Write this run's id to the caller's file (`TDTOBS_RUN_ID_OUT`), best-effort."""
    target = os.environ.get(RUN_ID_OUT_ENV)
    if not target:
        return
    with suppress(OSError):
        path = Path(target)
        path.parent.mkdir(parents=True, exist_ok=True)
        write_json(path, {"schema": 1, "run": run_id})


def protected_run_paths(root: Path, run_path: Path) -> list[Path]:
    """Read every published pointer so retention cannot break its own links."""
    names = {run_path.name}
    pointers = [root / "CURRENT"]
    last_dir = root / LAST_DIR
    if last_dir.is_dir():
        pointers.extend(sorted(last_dir.glob("*.json")))
    for pointer in pointers:
        try:
            text = pointer.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if not text or len(text) > 4096 or "\n" in text:
            continue
        if text.startswith("{"):
            try:
                value = json.loads(text)
            except ValueError:
                continue
            candidate = value.get("run") if isinstance(value, dict) else None
        else:
            candidate = text
        if isinstance(candidate, str) and RUN_DIR_NAME.fullmatch(candidate):
            names.add(candidate)
    return [root / name for name in sorted(names) if RUN_DIR_NAME.fullmatch(name)]
