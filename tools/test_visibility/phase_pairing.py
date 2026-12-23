"""Pair raw phase events; xdist controller and worker can repeat one execution."""

from __future__ import annotations

from typing import Any


def phase_state(events: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    begins: dict[str, dict[str, Any]] = {}
    ends: set[str] = set()
    issues: list[str] = []
    for event in events:
        kind = event.get("kind")
        phase_id = event.get("phase_id")
        if kind == "phase.begin":
            if not phase_id or phase_id in begins:
                issues.append("duplicate_phase_begin")
                continue
            begins[phase_id] = event
        elif kind == "phase.end":
            if not phase_id or phase_id not in begins:
                issues.append("orphan_phase_end")
                continue
            ends.add(phase_id)
    complete = {
        (event.get("payload", {}).get("nodeid"), event.get("phase"), event.get("attempt"))
        for key, event in begins.items()
        if key in ends
    }
    open_phases = [
        event
        for key, event in begins.items()
        if key not in ends
        and (event.get("payload", {}).get("nodeid"), event.get("phase"), event.get("attempt"))
        not in complete
    ]
    return open_phases, issues
