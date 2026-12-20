"""Runner-neutral Markdown renderers shared by the observer and its adapters."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .common import read_json
from .summary import (
    EMPTY_COUNTS,
    PHASES,
    REASON_CODES,
    safe_location,
    sanitize,
)
from .summary import (
    render as render_v1,
)


def render_versioned(summary: dict[str, Any]) -> str:
    """Version 2 is the frozen non-Vitest renderer; older runs stay readable."""
    version = str((summary.get("renderer") or {}).get("version") or "1")
    return render_v2(summary) if version == "2" else render_v1(summary)


def render_for_run(summary: dict[str, Any], run_path: Path) -> str:
    """Use the renderer bound to the run's manifest, never a summary claim."""
    try:
        manifest = read_json(run_path / "manifest.json")
    except (OSError, ValueError):
        manifest = {}
    if manifest.get("runner") == "vitest":
        from .vtsummary import render_v3

        return render_v3(summary)
    return render_versioned(summary)


def render_v2(summary: dict[str, Any]) -> str:
    """The frozen second renderer: counts, evidence and no private labels."""
    counts = summary.get("counts", EMPTY_COUNTS)
    timing = summary.get("timing", {})
    slow = next(iter(timing.get("top_cases", [])), None) or next(
        iter(timing.get("top_phases", [])), None
    )
    slowest = (
        f"slowest={safe_location(slow.get('file', '?'), Path.cwd())}:"
        f"{slow.get('line') or '?'} "
        f"{sanitize(slow.get('phase'), PHASES) if slow.get('phase') else 'case'} "
        f"{slow.get('duration_ms', 0)}ms; "
        if slow
        else ""
    )
    failure = summary.get("first_failure")
    failure_text = ""
    if failure:
        reason = sanitize(failure.get("reason", {}).get("code", "?"), REASON_CODES)
        failure_text = (
            f"failure={safe_location(failure.get('file', '?'), Path.cwd())}:"
            f"{failure.get('line') or '?'} {reason} "
            f"{failure.get('fingerprint', '?')}; "
        )
    globals_text = "".join(
        f"global={item['index']}:{item['fingerprint']} "
        f"native=playwright.json:{str(item.get('native_sha256') or '')[:12]}; "
        for item in summary.get("diagnostics", {}).get("global_errors", [])
    )
    opened = summary.get("last_open") or {}
    return (
        f"{str(summary.get('verdict', 'unknown')).upper()} {summary.get('stage', '?')} "
        f"{summary.get('wall_ms', 0) / 1000:.1f}s — "
        f"{counts.get('passed', 0)} pass / {counts.get('failed', 0)} fail / "
        f"{counts.get('skipped', 0)} skip / {counts.get('xfail', 0)} xfail / "
        f"{counts.get('not_run', 0)} not run / {counts.get('flaky', 0)} flaky / "
        f"{counts.get('interrupted', 0)} interrupted / {counts.get('killed', 0)} killed / "
        f"{counts.get('setup_rows', 0)} setup / {counts.get('unknown', 0)} unknown; "
        f"{slowest}{failure_text}{globals_text}"
        f"open={sanitize(opened.get('phase'), PHASES) if opened.get('phase') else 'none'}; "
        f"renderer=v2; raw={str(summary.get('raw_digest', ''))[:12]}\n"
    )
