"""Rebuild a redacted, digest-bound summary from raw observation artifacts."""

from __future__ import annotations

import hashlib
import json
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .binding import candidate_hash, git_sha
from .collection import facts
from .common import canonical, digest_bytes, digest_file, raw_digest, read_json
from .killer import for_run
from .killer import line as killer_line
from .native import NativeReport, junit_key, parse_junit
from .reason_codes import VITEST_REASON_CODES

EMPTY_COUNTS = {
    "passed": 0,
    "failed": 0,
    "skipped": 0,
    "xfail": 0,
    "not_run": 0,
    "still_running": 0,
    "killed": 0,
    "unknown": 0,
}
KILL_CODES = {124, 130, 137, 143}
REQUIRED_EVENT_KEYS = {
    "kind",
    "run",
    "stage",
    "pid",
    "local_sequence",
    "ts_utc",
    "mono_ms",
}

# One allowlist for both renderers and both builders. A raw label locates an
# event; it is never authority for a published phase, kind or reason code.
PHASES = {
    "build",
    "webServer",
    "globalSetup",
    "globalTeardown",
    "setup_project",
    "attempt",
    "teardown",
    "process",
    "guard",
    "setup",
    "call",
}
PHASE_KINDS = set(PHASES)
REASON_CODES = {
    "open",
    "timeout",
    "hook_timeout",
    "before_all",
    "failed",
    "failure",
    "assertion",
    "ok",
    "skip",
    "xfail",
    "global_error",
    "port_held",
    "port_free",
    "unvalidated_owner",
    "setup_error",
} | VITEST_REASON_CODES


def sanitize(value: Any, allowed: set[str]) -> str:
    """Return an allowlisted code or an opaque, body-free classification."""
    text = str(value)
    return text if text in allowed else f"unclassified:{digest_bytes(text.encode('utf-8'))[:12]}"


def load_events(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    events: list[dict[str, Any]] = []
    issues: list[str] = []
    if not path.is_file():
        return events, ["events_missing"]
    seen: dict[tuple[Any, Any], dict[str, Any]] = {}
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            issues.append(f"blank_event:{line_number}")
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            issues.append(f"malformed_event:{line_number}")
            continue
        if not isinstance(event, dict) or not event.keys() >= REQUIRED_EVENT_KEYS:
            issues.append(f"bad_event_shape:{line_number}")
            continue
        pid, sequence = event["pid"], event["local_sequence"]
        if not isinstance(pid, int) or not isinstance(sequence, int) or sequence <= 0:
            issues.append(f"bad_event_identity:{line_number}")
            continue
        phase_id = event.get("phase_id")
        if event.get("kind") == "phase.begin" and (
            not isinstance(phase_id, str) or not phase_id.endswith(f":{pid}:{sequence}")
        ):
            issues.append(f"bad_phase_identity:{line_number}")
            continue
        if phase_id is not None and not isinstance(phase_id, str):
            issues.append(f"bad_phase_reference:{line_number}")
            continue
        identity = (pid, sequence)
        if identity in seen:
            if seen[identity] != event:
                issues.append(f"conflicting_event:{line_number}")
            continue
        seen[identity] = event
        events.append(event)
    return events, issues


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
    return [event for key, event in begins.items() if key not in ends], issues


def _utc(event: dict[str, Any]) -> datetime | None:
    try:
        return datetime.fromisoformat(event["ts_utc"].replace("Z", "+00:00"))
    except (KeyError, ValueError, TypeError):
        return None


def _fresh_heartbeat(events: list[dict[str, Any]]) -> bool:
    stamps: list[datetime] = []
    for event in events:
        if event.get("kind") != "heartbeat":
            continue
        stamp = _utc(event)
        if stamp is not None:
            stamps.append(stamp)
    if not stamps:
        return False
    age = (datetime.now(UTC) - max(stamps)).total_seconds()
    return 0 <= age < 6


def safe_location(file_name: Any, cwd: Path) -> str:
    """Reduce any path that may leave cwd to a bare basename."""
    if not isinstance(file_name, str) or not file_name:
        return ""
    path = Path(file_name)
    if ".." in path.parts:
        return path.name
    if path.is_absolute():
        try:
            path = path.relative_to(cwd)
        except ValueError:
            return path.name
    try:
        (cwd / path).resolve().relative_to(cwd.resolve())
    except ValueError:
        return path.name
    return path.as_posix()


def fingerprint(nodeid: str, kind: str, code: str) -> str:
    payload = canonical(["pytest", nodeid, kind, code]).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:12]


def _reason_for(nodeid: str, outcome: str, events: list[dict[str, Any]]) -> str:
    if outcome == "xfail":
        return "xfail"
    if outcome == "skipped":
        return "skip"
    for event in events:
        if (
            event.get("kind") == "phase.end"
            and event.get("payload", {}).get("nodeid") == nodeid
            and event["payload"].get("outcome") == "failed"
        ):
            return sanitize(event["payload"].get("reason_code", "failure"), REASON_CODES)
    return "assertion" if outcome == "failed" else "ok"


def _native_report(
    manifest: dict[str, Any], run_path: Path, issues: list[str]
) -> NativeReport | None:
    if not manifest.get("is_pytest"):
        return None
    path = run_path / "native" / "pytest.xml"
    if not path.is_file():
        issues.append("native_report_missing")
        return None
    try:
        report = parse_junit(path)
    except (OSError, ValueError, TypeError, ET.ParseError) as error:
        issues.append(f"native_report_unreadable:{type(error).__name__}")
        return None
    if not report.valid:
        issues.append("native_report_inconsistent")
    return report


def facts_for_page(events: list[dict[str, Any]]) -> dict[str, Any] | None:
    """`collection.facts`, under the name the page reads (one import, no second parser)."""
    return facts(events)


def _discovered(
    events: list[dict[str, Any]], report: NativeReport | None
) -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    for event in events:
        if event.get("kind") != "collection.finish":
            continue
        payload = event.get("payload", {})
        nodeid = payload.get("nodeid")
        if isinstance(nodeid, str) and nodeid:
            found[nodeid] = {"file": payload.get("file"), "line": payload.get("line")}
    if not found and report is not None:
        for case in report.cases:
            found[case.key] = {"file": case.file, "line": case.line}
    return found


def build_summary(
    run_path: Path, *, cwd: Path | None = None, require_published: bool = True
) -> dict[str, Any]:
    cwd = cwd or Path.cwd()
    try:
        manifest = read_json(run_path / "manifest.json")
    except (OSError, ValueError):
        return {
            "schema": 1,
            "run": run_path.name,
            "stage": "unknown",
            "verdict": "unknown",
            "stale": [],
            "observer_error": "manifest_unreadable",
            "counts": dict(EMPTY_COUNTS, unknown=1),
            "raw_digest": "",
        }

    events, issues = load_events(run_path / "events.jsonl")
    open_phases, phase_issues = phase_state(events)
    issues.extend(phase_issues)
    # A file that could not be imported made this run measure nothing: say `unknown`, never
    # count the missing tests as absent work.
    collection = facts_for_page(events)
    if collection:
        issues.append("collection_error")
    report = _native_report(manifest, run_path, issues)

    digest_now = raw_digest(run_path)
    published: dict[str, Any] = {}
    summary_file = run_path / "summary.json"
    if not summary_file.is_file():
        if require_published:
            issues.append("published_summary_missing")
    else:
        try:
            published = read_json(summary_file)
        except (OSError, ValueError):
            issues.append("published_summary_unreadable")
        else:
            if published.get("raw_digest") != digest_now:
                issues.append("raw_digest_mismatch")
            if published.get("binding_id") != manifest.get("binding_id"):
                issues.append("binding_mismatch")

    exit_code: int | None = None
    termination: str | None = None
    wall_ms = 0
    exit_payload: dict[str, Any] = {}
    for event in events:
        if event.get("kind") == "run.exit":
            payload = event.get("payload", {})
            exit_code = payload.get("exit")
            termination = payload.get("termination")
            wall_ms = int(payload.get("wall_ms", 0))
            exit_payload = payload if isinstance(payload, dict) else {}
    if exit_code is not None and not isinstance(exit_code, int):
        issues.append("bad_exit")
        exit_code = None
    for event in events:
        if event.get("kind") == "stage.end" and event.get("stage") == manifest.get("stage"):
            wall_ms = int(event.get("payload", {}).get("wall_ms", wall_ms))
    # Who ended the run and what it cost (`killer.py`: a receipt refines a kill only).
    receipt = manifest.get("memguard_receipt")
    killer = for_run(exit_payload, receipt if isinstance(receipt, str) else None)

    if manifest.get("runner") == "vitest":
        from .vtsummary import VitestContext, build_vt_summary

        return build_vt_summary(
            VitestContext(
                run_path=run_path,
                cwd=cwd,
                manifest=manifest,
                events=events,
                issues=issues,
                exit_code=exit_code,
                termination=termination,
                wall_ms=wall_ms,
                open_phases=open_phases,
                require_published=require_published,
                digest_now=digest_now,
                published=published,
            )
        )

    discovered = _discovered(events, report)
    native_by_key = {case.key: case for case in report.cases} if report else {}
    available: dict[str, int] = {}
    for case in report.cases if report else ():
        available[case.key] = available.get(case.key, 0) + 1
    unaccounted: list[tuple[str, dict[str, Any]]] = []
    node_by_key: dict[str, str] = {}
    for nodeid in discovered:
        node_by_key.setdefault(junit_key(nodeid), nodeid)
    for nodeid, location in discovered.items():
        key = junit_key(nodeid)
        if available.get(key, 0) > 0:
            available[key] -= 1
            continue
        unaccounted.append(
            (
                nodeid,
                {
                    "file": safe_location(location.get("file"), cwd),
                    "line": location.get("line"),
                    "fingerprint": fingerprint(nodeid, "unaccounted", "not_run"),
                },
            )
        )
    heartbeat_live = _fresh_heartbeat(events)
    terminated = exit_code in KILL_CODES or termination is not None
    killed = terminated or (bool(open_phases) and exit_code is None and not heartbeat_live)
    killed_nodes = {event.get("payload", {}).get("nodeid") for event in open_phases}
    # A killed phase owns its unit; it is not also an unexecuted not_run unit.
    # Before stage exit, other discovered IDs are pending, not not_run.
    not_run = (
        [entry for nodeid, entry in unaccounted if nodeid not in killed_nodes]
        if exit_code is not None
        else []
    )

    counts = dict(EMPTY_COUNTS)
    if report is not None:
        counts["passed"] = report.passed
        counts["failed"] = report.failures + report.errors
        counts["skipped"] = report.skipped - report.xfail
        counts["xfail"] = report.xfail
    counts["not_run"] = len(not_run)
    if killed:
        # A truncated or absent native report is expected after a kill.
        issues = [
            issue
            for issue in issues
            if issue not in {"native_report_missing", "native_report_inconsistent"}
        ]
        counts["killed"] = len(open_phases) or 1
    elif exit_code is None:
        counts["still_running"] = len(open_phases) + len(unaccounted)

    if manifest.get("is_pytest") is False and exit_code == 0:
        issues.append("outcome_authority_missing")
    if issues:
        counts["unknown"] = 1

    if issues:
        verdict = "unknown"
    elif killed:
        verdict = "killed"
    elif exit_code is None:
        verdict = "indeterminate"
    elif exit_code == 0:
        complete = (
            report is not None
            and report.valid
            and not open_phases
            and counts["not_run"] == 0
            and counts["failed"] == 0
            and bool(discovered)
            # Nothing ran: every case skipped (corpus parameter unset, model absent, skip in a
            # fixture). Zero passes with exit 0 is the blindest green the observer can issue,
            # and its whole product is "a blind gate is worse than a red one".
            and (counts["passed"] + counts["xfail"]) > 0
        )
        verdict = "green" if complete else "indeterminate"
    else:
        verdict = "red" if counts["failed"] > 0 else "indeterminate"

    failed_reports = [
        event
        for event in events
        if event.get("kind") == "phase.end" and event.get("payload", {}).get("outcome") == "failed"
    ]
    first_failure: dict[str, Any] | None = None
    if report is not None:
        failed_node = None
        if failed_reports:
            earliest = min(
                failed_reports,
                key=lambda event: _utc(event) or datetime.min.replace(tzinfo=UTC),
            )
            failed_node = earliest.get("payload", {}).get("nodeid")
        failed_cases = [case for case in report.cases if case.outcome == "failed"]
        if failed_node and junit_key(failed_node) in native_by_key:
            case = native_by_key[junit_key(failed_node)]
        else:
            case = failed_cases[0] if failed_cases else None
        if case is not None:
            nodeid = node_by_key.get(case.key, case.key)
            location = discovered.get(nodeid, {})
            code = _reason_for(nodeid, case.outcome, events)
            first_failure = {
                "file": safe_location(location.get("file") or case.file, cwd),
                "line": location.get("line") or case.line,
                "reason": {"kind": "test", "code": code},
                "fingerprint": fingerprint(nodeid, "test", code),
            }

    last_open: dict[str, Any] | None = None
    if open_phases:
        event = max(
            open_phases,
            key=lambda item: (
                _utc(item) or datetime.min.replace(tzinfo=UTC),
                item["mono_ms"],
            ),
        )
        payload = event.get("payload", {})
        nodeid = str(payload.get("nodeid", ""))
        code = sanitize(payload.get("outcome", "open"), REASON_CODES)
        last_open = {
            "phase": sanitize(event.get("phase"), PHASES),
            "pid": event["pid"],
            "phase_id": event.get("phase_id"),
            "file": safe_location(payload.get("file"), cwd),
            "line": payload.get("line"),
            "fingerprint": fingerprint(nodeid, "phase", code),
        }

    timing = {
        "setup_ms": _phase_total(events, "setup"),
        "call_ms": _phase_total(events, "call"),
        "teardown_ms": _phase_total(events, "teardown"),
        "setup_us": _phase_total_us(events, "setup"),
        "call_us": _phase_total_us(events, "call"),
        "teardown_us": _phase_total_us(events, "teardown"),
        "phase_sums_are_overlapping_worker_cost": True,
        "worker_sum_ms": sum(case.duration_ms for case in report.cases) if report else 0,
        "worker_sum_is_overlapping": True,
        "worker_sum_is_observed_cost_not_elapsed_wall": True,
        "top_cases": _top_cases(report, discovered, node_by_key, cwd),
        "top_phases": _top_phases(events, discovered, cwd),
        "retry_ms": None,
        "unknown": [] if report is not None and not issues else ["phase_timing"],
    }

    native_files = sorted(
        path.relative_to(run_path).as_posix()
        for path in (run_path / "native").glob("**/*")
        if path.is_file()
    )
    log_files = sorted(
        path.relative_to(run_path).as_posix()
        for path in (run_path / "logs").glob("**/*")
        if path.is_file()
    )
    return {
        "schema": 1,
        "run": manifest.get("run", run_path.name),
        "stage": manifest.get("stage", "unknown"),
        "verdict": verdict,
        "stale": [],
        "issues": sorted(set(issues)),
        "observer_error": published.get("observer_error"),
        "binding": {
            "git_sha": manifest.get("git_sha"),
            "candidate_hash": manifest.get("candidate_hash"),
            "command_digest": manifest.get("command_digest"),
            "selection_digest": digest_bytes(canonical(sorted(discovered)).encode("utf-8")),
            "selection_count": len(discovered),
            "workers": manifest.get("worker_class"),
            "retries": manifest.get("retry_class"),
            "runner_versions": manifest.get("runner_versions"),
            "db_class": manifest.get("db_class"),
            "cache_class": manifest.get("cache_class"),
            "input_hashes": manifest.get("input_hashes", {}),
        },
        "exit": exit_code,
        "termination": termination,
        "killer": killer,
        "killer_line": killer_line(killer) if killer else "",
        "wall_ms": wall_ms,
        "counts": counts,
        "timing": timing,
        "coverage": {
            "discovered": len(discovered),
            "accounted": len(discovered) - len(not_run),
            "not_run": not_run,
        },
        "first_failure": first_failure,
        "collection_errors": collection,
        "last_open": last_open,
        "critical_path": [],
        "critical_path_status": "unknown",
        "evidence": {
            "manifest": "manifest.json",
            "events": "events.jsonl",
            "native": native_files,
            "logs": log_files,
            "published_summary": summary_file.is_file(),
        },
        "binding_id": manifest.get("binding_id"),
        "raw_digest": digest_now,
    }


def _top_cases(
    report: NativeReport | None,
    discovered: dict[str, dict[str, Any]],
    node_by_key: dict[str, str],
    cwd: Path,
) -> list[dict[str, Any]]:
    if report is None:
        return []
    ranked = sorted(report.cases, key=lambda case: case.duration_ms, reverse=True)[:10]
    result: list[dict[str, Any]] = []
    for case in ranked:
        nodeid = node_by_key.get(case.key, case.key)
        location = discovered.get(nodeid, {})
        result.append(
            {
                "duration_ms": case.duration_ms,
                "outcome": case.outcome,
                "file": safe_location(location.get("file") or case.file, cwd),
                "line": location.get("line") or case.line,
                "fingerprint": fingerprint(nodeid, "case", case.outcome),
            }
        )
    return result


def _phase_rank_us(event: dict[str, Any]) -> int | None:
    """Ranking key on the µs axis: reported µs when present, else legacy ms x 1000.

    Exact ties keep input order (callers sort stably), so a legacy-only run
    ranks exactly as the old ms sort did.
    """
    payload = event.get("payload", {})
    us = payload.get("duration_us")
    if isinstance(us, int) and not isinstance(us, bool):
        return us
    ms = payload.get("duration_ms")
    return ms * 1000 if isinstance(ms, int) else None


def _phase_display_ms(payload: dict[str, Any]) -> int:
    """Displayed ms: derived from µs when present (µs // 1000), else reported ms."""
    us = payload.get("duration_us")
    if isinstance(us, int) and not isinstance(us, bool):
        return us // 1000
    return int(payload["duration_ms"])


def _top_phases(
    events: list[dict[str, Any]], discovered: dict[str, dict[str, Any]], cwd: Path
) -> list[dict[str, Any]]:
    ranked: list[tuple[int, dict[str, Any]]] = [
        (rank, event)
        for event in events
        if event.get("kind") == "phase.end" and (rank := _phase_rank_us(event)) is not None
    ]
    ranked.sort(key=lambda item: item[0], reverse=True)
    result: list[dict[str, Any]] = []
    for _rank, event in ranked[:10]:
        payload = event["payload"]
        nodeid = str(payload.get("nodeid", ""))
        location = discovered.get(nodeid, {})
        result.append(
            {
                "phase": sanitize(event.get("phase"), PHASES),
                "duration_ms": _phase_display_ms(payload),
                "file": safe_location(location.get("file") or payload.get("file"), cwd),
                "line": location.get("line") or payload.get("line"),
                "fingerprint": fingerprint(nodeid, "phase", payload.get("outcome", "")),
            }
        )
    return result


def _phase_total(events: list[dict[str, Any]], phase: str) -> int:
    return sum(
        int(event.get("payload", {}).get("duration_ms", 0))
        for event in events
        if event.get("kind") == "phase.end" and sanitize(event.get("phase"), PHASES) == phase
    )


def _phase_total_us(events: list[dict[str, Any]], phase: str) -> int | None:
    # None when no event of this phase carries µs (legacy/unsigned events):
    # a 0 would claim a measured zero the producer never reported.
    values = [
        payload["duration_us"]
        for event in events
        if event.get("kind") == "phase.end"
        and sanitize(event.get("phase"), PHASES) == phase
        and isinstance((payload := event.get("payload", {})).get("duration_us"), int)
        and not isinstance(payload["duration_us"], bool)
    ]
    return sum(values) if values else None


def with_staleness(
    summary: dict[str, Any], run_path: Path, *, cwd: Path | None = None
) -> dict[str, Any]:
    """Refuse evidence whose binding no longer describes the working tree."""
    cwd = cwd or Path.cwd()
    reasons: list[str] = []
    try:
        manifest = read_json(run_path / "manifest.json")
    except (OSError, ValueError):
        return dict(summary, verdict="unknown", stale=["manifest_unreadable"])
    if git_sha(cwd) != manifest.get("git_sha"):
        reasons.append("git_sha")
    if candidate_hash(cwd) != manifest.get("candidate_hash"):
        reasons.append("candidate")
    for name, path_text in manifest.get("input_paths", {}).items():
        path = Path(path_text)
        if not path.is_absolute():
            path = cwd / path
        if not path.is_file() or digest_file(path) != manifest.get("input_hashes", {}).get(name):
            reasons.append(f"input:{name}")

    # Old runs stay readable by their own id: a newer run never rewrites them.
    if reasons:
        counts = dict(summary.get("counts", EMPTY_COUNTS))
        counts["unknown"] = max(1, counts.get("unknown", 0))
        return dict(summary, verdict="unknown", stale=reasons, counts=counts)
    return dict(summary, stale=[])


def render(summary: dict[str, Any]) -> str:
    counts = summary.get("counts", EMPTY_COUNTS)
    open_phase = summary.get("last_open") or {}
    timing = summary.get("timing", {})
    slow = next(iter(timing.get("top_cases", [])), None) or next(
        iter(timing.get("top_phases", [])), None
    )
    slowest = (
        f"slowest={slow.get('file', '?')}:{slow.get('line') or '?'} "
        f"{sanitize(slow.get('phase'), PHASES) if slow.get('phase') else 'case'} "
        f"{slow.get('duration_ms', 0)}ms; "
        if slow
        else ""
    )
    failure = summary.get("first_failure")
    failure_text = (
        f"failure={failure.get('file', '?')}:{failure.get('line') or '?'} "
        f"{sanitize(failure.get('reason', {}).get('code', '?'), REASON_CODES)} "
        f"{failure.get('fingerprint', '?')}; "
        if failure
        else ""
    )
    return (
        f"{str(summary.get('verdict', 'unknown')).upper()} {summary.get('stage', '?')} "
        f"{summary.get('wall_ms', 0) / 1000:.1f}s — "
        f"{counts.get('passed', 0)} pass / {counts.get('failed', 0)} fail / "
        f"{counts.get('skipped', 0)} skip / {counts.get('xfail', 0)} xfail / "
        f"{counts.get('not_run', 0)} not run; "
        f"{slowest}"
        f"{failure_text}"
        f"open={sanitize(open_phase.get('phase'), PHASES) if open_phase.get('phase') else 'none'}; "
        f"raw={str(summary.get('raw_digest', ''))[:12]}\n"
    )
