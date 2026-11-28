"""Build the redacted, digest-bound Vitest summary from native reports."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .common import canonical, digest_bytes, digest_file
from .summary import (
    PHASES,
    REASON_CODES,
    _fresh_heartbeat,
    safe_location,
    sanitize,
)
from .summary import render as render_v1
from .vitest import (
    EMPTY_COUNTS,
    KILL_CODES,
    command_signature,
    parse_json,
    parse_junit,
    parse_list,
    reconcile,
    retry_bound,
    versions_digest,
    vitest_versions,
    vt_fingerprint,
)


@dataclass(frozen=True)
class VitestContext:
    run_path: Path
    cwd: Path
    manifest: dict[str, Any]
    events: list[dict[str, Any]]
    issues: list[str]
    exit_code: int | None
    termination: str | None
    wall_ms: int
    open_phases: list[dict[str, Any]]
    require_published: bool
    digest_now: str
    published: dict[str, Any]


def render_versioned(summary: dict[str, Any]) -> str:
    version = str((summary.get("renderer") or {}).get("version") or "1")
    return render_v3(summary) if version == "3" else render_v1(summary)


def build_vt_summary(ctx: VitestContext) -> dict[str, Any]:
    manifest = ctx.manifest
    mode = manifest.get("vitest_mode")
    issues = list(ctx.issues)
    if str((manifest.get("renderer") or {}).get("version")) != "3":
        issues.append("renderer_unsupported")
    bound_versions = (manifest.get("vitest") or {}).get("versions") or {}
    if vitest_versions(ctx.cwd) != bound_versions:
        issues.append("version_drift")

    discovery_path = ctx.run_path / "native" / "vitest-list.json"
    outcome_path = ctx.run_path / "native" / "vitest.json"
    junit_path = ctx.run_path / "native" / "vitest.junit.xml"
    discovery = _read(
        discovery_path, issues, lambda: parse_list(discovery_path, ctx.cwd)
    )
    outcome = (
        _read(outcome_path, issues, lambda: parse_json(outcome_path, ctx.cwd))
        if mode == "execute"
        else None
    )
    junit = (
        _read(junit_path, issues, lambda: parse_junit(junit_path, ctx.cwd))
        if mode == "execute"
        else None
    )

    command = [str(token) for token in manifest.get("command", [])]
    signature = command_signature(command)
    bound = retry_bound(command)
    if bound > 0:
        issues.append("attempts_unobservable")
    if (
        "discovery" in manifest.get("input_hashes", {})
        and discovery_path.is_file()
        and digest_file(discovery_path) != manifest["input_hashes"]["discovery"]
    ):
        issues.append("discovery_digest_mismatch")
    bound_key = manifest.get("vitest", {}).get("key_digest")
    if discovery is not None and bound_key and bound_key != discovery.key_digest:
        issues.append("discovery_key_mismatch")

    killed = _killed(ctx)
    if ctx.open_phases and not killed:
        issues.append("open_phase")
    reconciled = None
    if (
        discovery is not None
        and outcome is not None
        and junit is not None
        and mode == "execute"
    ):
        reconciled = reconcile(
            discovery,
            outcome,
            junit,
            command=command,
            exit_code=ctx.exit_code,
            termination=ctx.termination,
            heartbeat_live=_fresh_heartbeat(ctx.events),
            killed=killed,
        )
        issues.extend(reconciled.issues)
        for unit in reconciled.units:
            if unit.status == "flaky" and "RETRY_UNOBSERVABLE" not in issues:
                issues.append("RETRY_UNOBSERVABLE")
    elif discovery is not None and mode == "discovery":
        pass  # A list artifact has no outcome authority.
    elif mode == "execute" and discovery is not None:
        issues.append("native_report_missing")

    counts = dict(EMPTY_COUNTS)
    units: list[dict[str, Any]] = []
    if reconciled is not None:
        counts.update(reconciled.counts)
        units = [
            {
                "unit_key": item.key,
                "file": safe_location(item.file, ctx.cwd),
                "line": item.line,
                "full_name_fingerprint": item.fingerprint,
                "status": item.status,
                "reason_code": item.reason_code,
                "duration_ms": item.duration_ms,
                "source": item.source,
            }
            for item in reconciled.units
        ]
    unhandled = reconciled.unhandled if reconciled else 0
    if unhandled:
        counts["failed"] += unhandled
    if killed:
        counts["killed"] = max(1, counts["killed"] or len(ctx.open_phases))
    if issues:
        counts["unknown"] = max(1, counts["unknown"])

    verdict = _verdict(ctx, counts, issues, killed, mode, unhandled)
    not_run = [
        {
            "unit_key": unit["unit_key"],
            "file": unit["file"],
            "line": unit["line"],
            "reason_code": unit["reason_code"],
            "fingerprint": vt_fingerprint(
                unit["unit_key"], "unit", unit["reason_code"]
            ),
        }
        for unit in units
        if unit["status"] == "not_run"
    ]
    discovered = len(discovery.units) if discovery is not None else 0
    accounted = sum(unit["status"] != "not_run" for unit in units)
    first_failure = _first_failure(units, unhandled)
    attempts = {"observable": False, "retry_bound": bound, "values": None}
    timing_unknown = (
        ["attempts"]
        if bound > 0 or any(unit["status"] == "flaky" for unit in units)
        else []
    )
    return {
        "schema": 1,
        "run": manifest.get("run", ctx.run_path.name),
        "stage": manifest.get("stage", "unknown"),
        "verdict": verdict,
        "stale": [],
        "issues": sorted(set(issues)),
        "observer_error": ctx.published.get("observer_error"),
        "binding": _binding(ctx, discovery, signature, units),
        "exit": ctx.exit_code,
        "termination": ctx.termination,
        "wall_ms": ctx.wall_ms,
        "counts": counts,
        "attempts": attempts,
        "timing": _timing(units, discovery, timing_unknown),
        "coverage": {
            "discovered": discovered,
            "accounted": accounted,
            "not_run": not_run,
        },
        "units": units,
        "first_failure": first_failure,
        "last_open": _last_open(ctx),
        "critical_path": [],
        "critical_path_status": "unknown",
        "evidence": {
            "manifest": "manifest.json",
            "events": "events.jsonl",
            "native": sorted(
                path.relative_to(ctx.run_path).as_posix()
                for path in (ctx.run_path / "native").glob("**/*")
                if path.is_file()
            ),
            "logs": sorted(
                path.relative_to(ctx.run_path).as_posix()
                for path in (ctx.run_path / "logs").glob("**/*")
                if path.is_file()
            ),
            "published_summary": (ctx.run_path / "summary.json").is_file(),
        },
        "diagnostics": {
            "unhandled_errors": unhandled,
            "native_roles": [
                entry["role"] for entry in manifest.get("native_files", [])
            ],
        },
        "renderer": {"version": "3"},
        "binding_id": manifest.get("binding_id"),
        "raw_digest": ctx.digest_now,
    }


def _read(path: Path, issues: list[str], parser: Any) -> Any:
    if not path.is_file():
        issues.append("native_report_missing")
        return None
    try:
        return parser()
    except ValueError as error:
        detail = str(error)
        if detail.startswith("native_report_inconsistent"):
            issues.append("native_report_inconsistent")
        elif detail.startswith("native_report_"):
            issues.append(detail)
        else:
            issues.append(f"native_report_unreadable:{detail}")
        return None


def _killed(ctx: VitestContext) -> bool:
    return bool(
        ctx.termination
        or ctx.exit_code in KILL_CODES
        or any(event.get("kind") == "abort" for event in ctx.events)
        or any(event.get("payload", {}).get("guard_kill") for event in ctx.open_phases)
    )


def _verdict(
    ctx: VitestContext,
    counts: dict[str, int],
    issues: list[str],
    killed: bool,
    mode: str | None,
    unhandled: int,
) -> str:
    blocking = [issue for issue in issues if issue != "unhandled_error"]
    if blocking:
        return "unknown"
    if unhandled:
        return "red"
    if killed:
        return "killed"
    if ctx.exit_code is None:
        return "indeterminate"
    if mode == "discovery":
        return "indeterminate"
    if counts["failed"] or counts["setup_rows"]:
        return "red"
    if ctx.exit_code != 0:
        return "unknown"
    blocking = ("unknown", "not_run", "flaky", "pending_observed", "still_running")
    if any(counts[key] for key in blocking):
        return "unknown"
    if counts["skipped"] or counts["todo"]:
        return "indeterminate"
    return "green"


def _first_failure(
    units: list[dict[str, Any]], unhandled: int
) -> dict[str, Any] | None:
    if unhandled:
        return {
            "file": "",
            "line": None,
            "reason": {"kind": "global", "code": "UNHANDLED_ERROR", "params": {}},
            "fingerprint": vt_fingerprint("unhandled", "global", "UNHANDLED_ERROR"),
        }
    for unit in units:
        if unit["status"] not in {"failed", "flaky"}:
            continue
        return {
            "file": unit["file"],
            "line": unit["line"],
            "reason": {
                "kind": "test",
                "code": unit["reason_code"],
                "params": {"unit_key": unit["unit_key"]},
            },
            "fingerprint": vt_fingerprint(
                unit["unit_key"], "test", unit["reason_code"]
            ),
        }
    return None


def _last_open(ctx: VitestContext) -> dict[str, Any] | None:
    if not ctx.open_phases:
        return None
    event = max(
        ctx.open_phases,
        key=lambda item: (item.get("mono_ms", 0), item.get("ts_utc", "")),
    )
    payload = event.get("payload", {})
    code = sanitize(payload.get("reason_code", "open"), REASON_CODES)
    return {
        "phase": sanitize(event.get("phase"), PHASES),
        "pid": event.get("pid"),
        "phase_id": event.get("phase_id"),
        "file": "",
        "line": None,
        "reason": {"kind": "phase", "code": code, "params": {}},
        "fingerprint": vt_fingerprint(
            str(event.get("phase_id") or ""), "phase", "open"
        ),
    }


def _binding(
    ctx: VitestContext,
    discovery: Any,
    signature: dict[str, Any],
    units: list[dict[str, Any]],
) -> dict[str, Any]:
    vitest = ctx.manifest.get("vitest", {})
    keys = sorted(unit["unit_key"] for unit in units)
    return {
        "git_sha": ctx.manifest.get("git_sha"),
        "candidate_hash": ctx.manifest.get("candidate_hash"),
        "command_digest": ctx.manifest.get("command_digest"),
        "selection_digest": digest_bytes(canonical(keys).encode("utf-8")),
        "selection_count": len(keys),
        "workers": ctx.manifest.get("worker_class"),
        "retries": ctx.manifest.get("retry_class"),
        "runner_versions": ctx.manifest.get("runner_versions"),
        "db_class": ctx.manifest.get("db_class"),
        "cache_class": ctx.manifest.get("cache_class"),
        "input_hashes": ctx.manifest.get("input_hashes", {}),
        "vitest": {
            "discovery_digest": vitest.get("discovery_digest"),
            "key_digest": vitest.get("key_digest")
            or (discovery.key_digest if discovery else None),
            "test_file_digests": vitest.get("test_file_digests", {}),
            "versions_digest": vitest.get("versions_digest")
            or versions_digest(vitest.get("versions", {})),
            "command_signature": signature,
            "mode": ctx.manifest.get("vitest_mode"),
        },
    }


def _timing(
    units: list[dict[str, Any]], discovery: Any, unknown: list[str]
) -> dict[str, Any]:
    ranked = sorted(units, key=lambda unit: unit["duration_ms"], reverse=True)[:10]
    return {
        "setup_ms": 0,
        "call_ms": 0,
        "teardown_ms": 0,
        "phase_sums_are_overlapping_worker_cost": True,
        "worker_sum_ms": sum(unit["duration_ms"] for unit in units),
        "worker_sum_is_overlapping": True,
        "worker_sum_is_observed_cost_not_elapsed_wall": True,
        "top_cases": [
            {
                "duration_ms": unit["duration_ms"],
                "outcome": unit["status"],
                "file": unit["file"],
                "line": unit["line"],
                "fingerprint": vt_fingerprint(unit["unit_key"], "case", unit["status"]),
            }
            for unit in ranked
        ],
        "top_phases": [],
        "retry_ms": None,
        "unknown": unknown,
    }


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
