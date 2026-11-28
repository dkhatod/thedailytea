"""Parse and reconcile built-in Vitest list, JSON and JUnit reports.

The list artifact owns identity. JSON owns per-case outcome; JUnit is a second
author that must agree, never an arbiter. Raw messages, titles and absolute
paths are reduced to fingerprints before they reach a summary.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .common import canonical, digest_bytes, digest_file

EMPTY_COUNTS = {
    "passed": 0,
    "failed": 0,
    "skipped": 0,
    "xfail": 0,
    "not_run": 0,
    "still_running": 0,
    "killed": 0,
    "unknown": 0,
    "todo": 0,
    "flaky": 0,
    "setup_rows": 0,
    "pending_observed": 0,
}
KILL_CODES = {124, 130, 137, 143}
NATIVE_ROLES = {
    "vitest-list": "native/vitest-list.json",
    "vitest-json": "native/vitest.json",
    "vitest-junit": "native/vitest.junit.xml",
}
LIST_KEYS = {"name", "file", "location", "projectName"}
EXECUTION_FLAGS = {
    "--retry",
    "--bail",
    "--shard",
    "--project",
    "--pool",
    "--poolOptions",
    "--sequence.shuffle",
    "--sequence.seed",
    "--passWithNoTests",
    "--allowOnly",
    "--dangerouslyIgnoreUnhandledErrors",
    "--config",
    "--testNamePattern",
}


@dataclass(frozen=True)
class DiscoveryUnit:
    key: str
    project: str
    file: str
    absolute_file: str
    line: int
    column: int
    name: str

    @property
    def fingerprint(self) -> str:
        return name_fingerprint(self.name)


@dataclass(frozen=True)
class Discovery:
    units: tuple[DiscoveryUnit, ...]
    file_digests: dict[str, str]
    key_digest: str


@dataclass(frozen=True)
class JsonCase:
    file: str
    canonical_name: str
    status: str
    duration_ms: int
    failure_message: bool


@dataclass(frozen=True)
class JsonOutcome:
    cases: tuple[JsonCase, ...]
    totals: dict[str, int]
    success: bool


@dataclass(frozen=True)
class JunitCase:
    file: str
    name: str
    status: str
    duration_ms: int
    suite: str


@dataclass(frozen=True)
class JunitOutcome:
    cases: tuple[JunitCase, ...]
    tests: int
    failures: int
    errors: int
    skipped: int
    unhandled: int
    valid: bool


@dataclass(frozen=True)
class ReconciledUnit:
    key: str
    file: str
    line: int
    fingerprint: str
    status: str
    reason_code: str
    duration_ms: int
    source: str


@dataclass(frozen=True)
class Reconcile:
    units: tuple[ReconciledUnit, ...]
    counts: dict[str, int]
    issues: tuple[str, ...]
    unhandled: int


def name_fingerprint(name: str) -> str:
    return digest_bytes(name.encode("utf-8"))[:16]


def unit_key(name: str, file: str, line: int, column: int, project: str = "") -> str:
    payload = {
        "project": project,
        "file": file,
        "line": line,
        "column": column,
        "full_name_fingerprint": digest_bytes(name.encode("utf-8")),
    }
    return digest_bytes(canonical(payload).encode("utf-8"))[:16]


def vt_fingerprint(unit: str, kind: str, code: str) -> str:
    return digest_bytes(canonical(["vitest", unit, kind, code]).encode("utf-8"))[:12]


def relative_file(raw: Any, cwd: Path) -> str:
    if not isinstance(raw, str) or not raw:
        raise ValueError("native_report_unreadable:bad_file")
    path = Path(raw)
    if not path.is_absolute():
        path = cwd / path
    resolved = path.resolve()
    try:
        return resolved.relative_to(cwd.resolve()).as_posix()
    except ValueError as error:
        raise ValueError("native_report_unreadable:outside_cwd") from error


def parse_list(path: Path, cwd: Path) -> Discovery:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(f"native_report_unreadable:{type(error).__name__}") from error
    if not isinstance(data, list):
        raise ValueError("native_report_unreadable:bad_list")
    units: list[DiscoveryUnit] = []
    digests: dict[str, str] = {}
    seen: set[str] = set()
    for row in data:
        keys = set(row) if isinstance(row, dict) else set()
        if (
            not keys
            or not keys <= LIST_KEYS
            or not {"name", "file", "location"} <= keys
        ):
            raise ValueError("native_report_unreadable:bad_list_row")
        location = row["location"]
        if not isinstance(row["name"], str) or not isinstance(location, dict):
            raise ValueError("native_report_unreadable:bad_list_row")
        line, column = location.get("line"), location.get("column")
        if not isinstance(line, int) or not isinstance(column, int):
            raise ValueError("native_report_unreadable:bad_list_location")
        file = relative_file(row["file"], cwd)
        project = row.get("projectName", "")
        if not isinstance(project, str):
            raise ValueError("native_report_unreadable:bad_project")
        key = unit_key(row["name"], file, line, column, project)
        if key in seen:
            raise ValueError("duplicate_discovery")
        seen.add(key)
        absolute = str((cwd / file).resolve())
        digests[file] = (
            digest_file(Path(absolute)) if Path(absolute).is_file() else "missing"
        )
        units.append(
            DiscoveryUnit(key, project, file, absolute, line, column, row["name"])
        )
    return Discovery(
        units=tuple(units),
        file_digests=digests,
        key_digest=digest_bytes(canonical(sorted(seen)).encode("utf-8")),
    )


def _status(value: Any) -> str:
    mapping = {
        "fail": "failed",
        "failed": "failed",
        "pass": "passed",
        "passed": "passed",
        "run": "pending",
        "queued": "pending",
        "pending": "pending",
        "skip": "skipped",
        "skipped": "skipped",
        "todo": "todo",
        "only": "pending",
    }
    return mapping.get(str(value), "unknown")


def parse_json(path: Path, cwd: Path) -> JsonOutcome:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ValueError(f"native_report_unreadable:{type(error).__name__}") from error
    if not isinstance(data, dict) or not isinstance(data.get("testResults"), list):
        raise ValueError("native_report_unreadable:bad_shape")
    cases: list[JsonCase] = []
    for file_result in data["testResults"]:
        if not isinstance(file_result, dict) or not isinstance(
            file_result.get("assertionResults"), list
        ):
            raise ValueError("native_report_unreadable:bad_file_result")
        file = relative_file(file_result.get("name"), cwd)
        for raw in file_result["assertionResults"]:
            if not isinstance(raw, dict):
                raise ValueError("native_report_unreadable:bad_case")
            ancestors = raw.get("ancestorTitles")
            title = raw.get("title")
            status = _status(raw.get("status"))
            if (
                not isinstance(ancestors, list)
                or not all(isinstance(item, str) for item in ancestors)
                or not isinstance(title, str)
                or status == "unknown"
            ):
                raise ValueError("native_report_unreadable:bad_case_identity")
            # The built-in JSON reporter space-joins fullName; collection uses
            # " > ". ancestorTitles + title is the runner-neutral identity.
            canonical_name = " > ".join([*ancestors, title])
            failures = raw.get("failureMessages")
            cases.append(
                JsonCase(
                    file=file,
                    canonical_name=canonical_name,
                    status=status,
                    duration_ms=int(raw.get("duration", 0))
                    if isinstance(raw.get("duration", 0), (int, float))
                    else 0,
                    failure_message=bool(failures)
                    if isinstance(failures, list)
                    else False,
                )
            )
    # Zero assertion rows are legal when a setup hook failed; discovery and
    # JUnit decide whether that is an empty suite or an incomplete run.
    statuses = Counter(case.status for case in cases)
    totals = {
        "numTotalTests": len(cases),
        "numPassedTests": statuses["passed"],
        "numFailedTests": statuses["failed"],
        "numPendingTests": statuses["pending"] + statuses["skipped"],
        "numTodoTests": statuses["todo"],
    }
    for name, expected in totals.items():
        value = data.get(name)
        if isinstance(value, int) and value != expected:
            raise ValueError(f"native_report_inconsistent:{name}")
    return JsonOutcome(tuple(cases), totals, bool(data.get("success", False)))


def parse_junit(path: Path, cwd: Path) -> JunitOutcome:
    try:
        root = ET.parse(path).getroot()  # noqa: S314 - locally generated JUnit
    except (OSError, ET.ParseError, ValueError) as error:
        raise ValueError(f"native_report_unreadable:{type(error).__name__}") from error
    suites = (
        list(root.iter("testsuite"))
        if root.tag == "testsuites"
        else ([root] if root.tag == "testsuite" else [])
    )
    if not suites:
        raise ValueError("native_report_unreadable:no_suite")
    cases: list[JunitCase] = []
    unhandled = 0
    for suite in suites:
        is_unhandled = "unhandled errors" in str(suite.attrib.get("name", "")).lower()
        for node in suite.iter("testcase"):
            tags = {child.tag for child in node}
            if "failure" in tags or "error" in tags:
                status = "failed"
            elif "skipped" in tags:
                status = "skipped"
            else:
                status = "unclassified"
            if is_unhandled:
                unhandled += 1
                continue
            try:
                file = relative_file(node.attrib.get("classname"), cwd)
            except ValueError:
                file = ""
            duration = node.attrib.get("time", "0")
            cases.append(
                JunitCase(
                    file=file,
                    name=str(node.attrib.get("name", "")),
                    status=status,
                    duration_ms=int(float(duration) * 1000)
                    if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", duration)
                    else 0,
                    suite=str(suite.attrib.get("name", "")),
                )
            )
    if not cases and not unhandled:
        raise ValueError("native_report_unreadable:no_cases")

    def total(name: str) -> int:
        values = [suite.attrib.get(name) for suite in suites]
        if any(value is None for value in values):
            return -1
        try:
            return sum(int(value) for value in values if value is not None)
        except (TypeError, ValueError):
            return -1

    names = ("tests", "failures", "errors", "skipped")
    tests, failures, errors, skipped = (total(name) for name in names)
    failed = sum(case.status == "failed" for case in cases)
    counted_skipped = sum(case.status == "skipped" for case in cases)
    valid = (
        tests == len(cases) + unhandled
        and failures + errors == failed + unhandled
        and skipped == counted_skipped
    )
    return JunitOutcome(
        tuple(cases), tests, failures, errors, skipped, unhandled, valid
    )


def command_option(command: list[str], name: str) -> str | None:
    """Read an explicit execution flag; the observer's own flags are ignored."""
    text = " ".join(str(token) for token in command)
    match = re.search(rf"{re.escape(name)}(?:=([^\s]+)|\s+([^\s]+))", text)
    if not match:
        return None
    return match.group(1) or match.group(2)


def command_signature(command: list[str]) -> dict[str, Any]:
    text = " ".join(str(token) for token in command)
    return {
        "flags": sorted(
            {
                flag
                for flag in re.findall(r"--[A-Za-z][\w.-]*", text)
                if flag in EXECUTION_FLAGS or flag in {"--bail", "--retry"}
            }
        ),
        "retry": command_option(command, "--retry"),
        "bail": command_option(command, "--bail"),
        "shard": command_option(command, "--shard"),
        "project": command_option(command, "--project"),
    }


def _package_version(cwd: Path, package: str) -> str:
    for base in (cwd / "frontend" / "node_modules", cwd / "node_modules"):
        path = base / package / "package.json"
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return "unavailable"
        version = data.get("version") if isinstance(data, dict) else None
        return str(version) if isinstance(version, str) else "unavailable"
    return "unavailable"


def node_version() -> str:
    """Explicit fixture value first; otherwise the installed node binary."""
    override = os.environ.get("TDT_VITEST_NODE_VERSION")
    if override:
        return override
    executable = shutil.which("node")
    if executable is None:
        return "unavailable"
    try:
        result = subprocess.run(
            [executable, "--version"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unavailable"
    return result.stdout.strip() if result.returncode == 0 else "unavailable"


def vitest_versions(cwd: Path) -> dict[str, str]:
    return {
        "vitest": _package_version(cwd, "vitest"),
        "vite": _package_version(cwd, "vite"),
        "node": node_version(),
    }


def versions_digest(versions: dict[str, str]) -> str:
    return digest_bytes(canonical(versions).encode("utf-8"))


def retry_bound(command: list[str]) -> int:
    raw = command_option(command, "--retry")
    if raw is None:
        return 0
    try:
        return max(0, int(raw))
    except ValueError:
        return -1


def _json_candidates(cases: list[JsonCase], unit: DiscoveryUnit) -> list[JsonCase]:
    # Never use JSON location: real built-in rows omit it entirely.
    return [
        case
        for case in cases
        if case.file == unit.file
        and name_fingerprint(case.canonical_name) == unit.fingerprint
    ]


def _junit_candidates(cases: list[JunitCase], unit: DiscoveryUnit) -> list[JunitCase]:
    # The default JUnit name is the full title. A file match alone would let
    # an injected hook row pass itself off as a discovered case.
    return [
        case
        for case in cases
        if case.file == unit.file and name_fingerprint(case.name) == unit.fingerprint
    ]


def reconcile(
    discovery: Discovery,
    outcome: JsonOutcome,
    junit: JunitOutcome,
    *,
    command: list[str],
    exit_code: int | None,
    termination: str | None,
    heartbeat_live: bool,
    killed: bool,
) -> Reconcile:
    """Bind list keys to both outcome reports; every unmatched row is an issue."""
    issues: list[str] = []
    if not discovery.units:
        issues.append("discovery_empty")
    if not junit.valid:
        issues.append("native_report_inconsistent")
    if junit.unhandled:
        issues.append("unhandled_error")
    bound = retry_bound(command)
    expected = Counter((unit.file, unit.fingerprint) for unit in discovery.units)
    actual = Counter((case.file, name_fingerprint(case.name)) for case in junit.cases)
    json_actual = Counter(
        (case.file, name_fingerprint(case.canonical_name)) for case in outcome.cases
    )
    for label, count in json_actual.items():
        if expected.get(label, 0) and count > expected[label]:
            issues.append(
                f"duplicate_outcome:{vt_fingerprint(label[1], 'json', 'duplicate')}"
            )
    for label, count in actual.items():
        if expected.get(label, 0) and count > expected[label]:
            issues.append(
                f"duplicate_outcome:{vt_fingerprint(label[1], 'junit', 'duplicate')}"
            )
    if bound < 0:
        issues.append("binding_malformed")
        bound = 0

    available_json = list(outcome.cases)
    available_junit = list(junit.cases)
    matched_json: dict[str, JsonCase] = {}
    matched_junit: dict[str, JunitCase] = {}
    units: list[ReconciledUnit] = []
    for unit in discovery.units:
        json_match = next(iter(_json_candidates(available_json, unit)), None)
        if json_match is not None:
            available_json.remove(json_match)
            matched_json[unit.key] = json_match
        junit_match = next(iter(_junit_candidates(available_junit, unit)), None)
        if junit_match is not None:
            available_junit.remove(junit_match)
            matched_junit[unit.key] = junit_match

        status, reason, duration_ms, source = _classify(
            unit,
            json_match,
            junit_match,
            issues,
            bound,
            exit_code,
            termination,
            heartbeat_live,
            killed,
            bool(command_option(command, "--bail")),
        )
        units.append(
            ReconciledUnit(
                unit.key,
                unit.file,
                unit.line,
                unit.fingerprint,
                status,
                reason,
                duration_ms,
                source,
            )
        )

    # A failed hook/file row is a setup row, not a test case. Its dependents
    # are not_run with HOOK_ERROR and cannot be reported as passed.
    setup_files: set[str] = set()
    for case in available_junit:
        if case.status == "failed" and case.file:
            setup_files.add(case.file)
            units = [
                ReconciledUnit(
                    u.key,
                    u.file,
                    u.line,
                    u.fingerprint,
                    "not_run",
                    "HOOK_ERROR",
                    0,
                    "vitest-list",
                )
                if u.file == case.file
                else u
                for u in units
            ]
        else:
            issues.append(f"orphan:{vt_fingerprint(case.name, 'junit', case.status)}")

    for case in available_json:
        label = vt_fingerprint(case.canonical_name, "json", case.status)
        issues.append(f"orphan:{label}")
        if case.status in {"skipped", "todo"}:
            # Count it, but never let an unbound row become a pass.
            units = [
                *units,
                ReconciledUnit(
                    label,
                    case.file,
                    0,
                    name_fingerprint(case.canonical_name),
                    case.status,
                    "ORPHAN",
                    case.duration_ms,
                    "vitest-json",
                ),
            ]
    hooked = {unit.key for unit in units if unit.reason_code == "HOOK_ERROR"}
    for unit in discovery.units:
        if (
            unit.key not in hooked
            and unit.key not in matched_json
            and unit.key not in matched_junit
        ):
            issues.append(f"silent_omission:{unit.key[:12]}")

    counts = dict(EMPTY_COUNTS)
    for unit in units:
        if unit.status in counts:
            counts[unit.status] += 1
        if unit.reason_code == "PENDING_OBSERVED" or (
            unit.status == "not_run"
            and unit.reason_code == "QUEUED_AT_END"
            and exit_code is not None
        ):
            counts["pending_observed"] += 1
    counts["setup_rows"] = len(setup_files)
    counts["failed"] += len(setup_files)
    if issues:
        counts["unknown"] = 1
    return Reconcile(tuple(units), counts, tuple(sorted(set(issues))), junit.unhandled)


def _classify(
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
