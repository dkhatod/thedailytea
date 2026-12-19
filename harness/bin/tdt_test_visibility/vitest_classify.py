"""Decide one Vitest row's outcome from the two reports that describe it.

Split out of ``vitest.py`` at its recorded size budget. The rule lives here
and nowhere else: JSON is the outcome author, JUnit is a second author that
may only agree (a disagreement is `native_report_inconsistent`, never a
silent override), and a missing JSON row is `not_run` with a *named* reason
so a killed, bailed or still-running row can never read as a pass.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover - annotations only, avoids an import cycle
    from .vitest import DiscoveryUnit, JsonCase, JunitCase

__all__ = ["classify_unit"]


def classify_unit(
    unit: DiscoveryUnit,
    json_case: JsonCase | None,
    junit_case: JunitCase | None,
    issues: list[str],
    retry: int,
    exit_code: int | None,
    termination: str | None,
    heartbeat_live: bool,
    killed: bool,
    bail: bool,
) -> tuple[str, str, int, str]:
    """(status, reason_code, duration_ms, source) for one unit."""
    duration = json_case.duration_ms if json_case else 0
    if json_case is None:
        reason = "MODULE_NOT_STARTED" if not junit_case else "QUEUED_AT_END"
        if killed or termination:
            reason = "INTERRUPTED"
        elif bail and not killed:
            reason = "FILTER_DESELECTED"
        return "not_run", reason, duration, "vitest-list"
    status = json_case.status
    if status == "passed":
        output = "passed"
        code = "ok"
        if retry > 0 or json_case.failure_message:
            output, code = "flaky", "RETRY_UNOBSERVABLE"
            issues.append("RETRY_UNOBSERVABLE")
    elif status == "failed":
        output, code = "failed", "assertion"
    elif status == "skipped":
        output, code = "skipped", "SKIPPED"
    elif status == "todo":
        output, code = "todo", "TODO"
    elif status == "pending":
        if exit_code is None and heartbeat_live:
            output, code = "still_running", "QUEUED_AT_END"
        else:
            output, code = "not_run", "PENDING_OBSERVED"
    else:
        output, code = "unknown", "ORPHAN"
        issues.append(f"orphan:{unit.key[:12]}")

    if junit_case is not None:
        agrees = (
            (status == "failed" and junit_case.status == "failed")
            or (status in {"skipped", "todo"} and junit_case.status == "skipped")
            or (status == "passed" and junit_case.status in {"passed", "unclassified"})
            or (status == "pending" and junit_case.status == "unclassified")
        )
        if not agrees:
            issues.append("native_report_inconsistent")
    return output, code, duration, "vitest-json"
