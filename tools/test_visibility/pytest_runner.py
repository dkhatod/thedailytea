"""Pytest-only observer CLI hooks; imports no other test runner."""

from __future__ import annotations

import json
from pathlib import Path


def selection_ids(run_path: Path) -> set[str]:
    """Read discovered node IDs from the plugin's raw collection events."""
    ids: set[str] = set()
    with (run_path / "events.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("kind") == "collection.finish":
                nodeid = event.get("payload", {}).get("nodeid")
                if isinstance(nodeid, str):
                    ids.add(nodeid)
    return ids
