"""Renderer 3 for Vitest summaries: counts, timing, failure fingerprint and attempts."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .summary import PHASES, REASON_CODES, safe_location, sanitize
from .vitest import EMPTY_COUNTS


def render_v3(summary: dict[str, Any]) -> str:
    """Renderer 3 adds Vitest counts; it never prints titles or messages."""
    counts = summary.get("counts", EMPTY_COUNTS)
    timing = summary.get("timing", {})
    slow = next(iter(timing.get("top_cases", [])), None)
    slowest = (
        f"slowest={safe_location(slow.get('file', '?'), Path.cwd())}:{slow.get('line') or '?'} "
        f"case {slow.get('duration_ms', 0)}ms; "
        if slow
        else ""
    )
    failure = summary.get("first_failure")
    failure_text = (
        f"failure={safe_location(failure.get('file', '?'), Path.cwd())}:"
        f"{failure.get('line') or '?'} "
        f"{sanitize(failure.get('reason', {}).get('code', '?'), REASON_CODES)} "
        f"{failure.get('fingerprint', '?')}; "
        if failure
        else ""
    )
    opened = summary.get("last_open") or {}
    attempts = summary.get("attempts", {})
    return (
        f"{str(summary.get('verdict', 'unknown')).upper()} {summary.get('stage', '?')} "
        f"{summary.get('wall_ms', 0) / 1000:.1f}s — "
        f"{counts.get('passed', 0)} pass / {counts.get('failed', 0)} fail / "
        f"{counts.get('skipped', 0)} skip / {counts.get('todo', 0)} todo / "
        f"{counts.get('xfail', 0)} xfail / {counts.get('flaky', 0)} flaky / "
        f"{counts.get('pending_observed', 0)} pending / "
        f"{counts.get('not_run', 0)} not run / {counts.get('setup_rows', 0)} setup / "
        f"{counts.get('killed', 0)} killed / {counts.get('unknown', 0)} unknown; "
        f"{slowest}{failure_text}"
        f"attempts={'observable' if attempts.get('observable') else 'unobservable'}:"
        f"{attempts.get('retry_bound', 0)}; "
        f"open={sanitize(opened.get('phase'), PHASES) if opened.get('phase') else 'none'}; "
        f"renderer=v3; raw={str(summary.get('raw_digest', ''))[:12]}\n"
    )
