"""Read the caller-chosen run-id file the observer publishes (`TDTOBS_RUN_ID_OUT`)."""

from __future__ import annotations

import json
from pathlib import Path


def published_run_id(path: Path) -> str | None:
    """The run id `observe run` published to the caller's private file, or ``None``."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    run_id = data.get("run") if isinstance(data, dict) else None
    return run_id if isinstance(run_id, str) and run_id else None
