"""Vitest lake rows: units, failure excerpts and scrubbed samples from native reports."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from . import lake_ingest as _ingest
from .evidence_scrub import _redact_secrets, _scrub_paths
from .summary import safe_location
from .vitest import name_fingerprint

_VITEST_OUTCOME = {"passed": "passed", "failed": "failed", "skipped": "skipped"}
_VITEST_REASON_FALLBACK = {"passed": "ok", "failed": "assertion", "skipped": "skip"}
_EXCERPT_CAP = 500
_STACK_FILE_RE = re.compile(r"([^\s:'\"()\[\]]+\.(?:ts|tsx|js|jsx|mjs|cjs)):(\d+)")


def _native_rel_file(raw: Any, cwd: Path) -> str:
    if not isinstance(raw, str) or not raw:
        return ""
    path = Path(raw)
    if not path.is_absolute():
        return path.as_posix()
    try:
        return path.resolve().relative_to(cwd.resolve()).as_posix()
    except ValueError:
        return path.name


def _vitest_failure_excerpts(run_dir: Path, cwd: Path) -> dict[tuple[str, str], str]:
    """Map (file, full-name fingerprint) -> raw failureMessages[0] text.

    Lenient on purpose: the summary parser is strict and already decided
    identity/outcome; a missing or unreadable native report simply leaves
    failed rows unsigned instead of failing the ingest.
    """
    results = _ingest._load_json(run_dir / "native" / "vitest.json").get("testResults")
    found: dict[tuple[str, str], str] = {}
    if not isinstance(results, list):
        return found
    for file_result in results:
        if not isinstance(file_result, dict):
            continue
        cases = file_result.get("assertionResults")
        if not isinstance(cases, list):
            continue
        rel_file = _native_rel_file(file_result.get("name"), cwd)
        for case in cases:
            if not isinstance(case, dict):
                continue
            if str(case.get("status") or "").lower() not in {"failed", "fail"}:
                continue
            messages = case.get("failureMessages")
            if not isinstance(messages, list) or not messages:
                continue
            message = messages[0]
            if not isinstance(message, str) or not message.strip():
                continue
            ancestors = case.get("ancestorTitles")
            title = case.get("title")
            if not isinstance(title, str):
                continue
            if not isinstance(ancestors, list) or not all(
                isinstance(item, str) for item in ancestors
            ):
                continue
            fingerprint = name_fingerprint(" > ".join([*ancestors, title]))
            found.setdefault((rel_file, fingerprint), message)
            found.setdefault((Path(rel_file).name, fingerprint), message)
    return found


def _vitest_excerpt(message: str, unit_file: str, unit_line: int | None) -> str:
    """Bound one native failure message to a plugin-shaped excerpt.

    First line is the body (scrubbed, whitespace-collapsed, <=120 chars);
    location is basename:line from the first stack frame for the unit's
    file (else the first file frame, else the unit location). Total <=500.
    """
    lines = message.splitlines()
    body_source = lines[0] if lines else ""
    body = re.sub(r"\s+", " ", _redact_secrets(_scrub_paths(body_source))).strip()[
        : _ingest._BODY_CAP
    ]
    frames = [
        (Path(match.group(1)).name, match.group(2))
        for line in lines[1:]
        for match in _STACK_FILE_RE.finditer(line)
    ]
    if not frames:
        frames = [
            (Path(match.group(1)).name, match.group(2))
            for match in _STACK_FILE_RE.finditer(message)
        ]
    want = Path(unit_file).name if unit_file else ""
    picked = next((frame for frame in frames if frame[0] == want), None) or (
        frames[0] if frames else None
    )
    location = ""
    if picked is not None:
        location = f"{picked[0]}:{picked[1]}"
    elif unit_file:
        location = (
            f"{Path(unit_file).name}:{unit_line}" if unit_line is not None else Path(unit_file).name
        )
    text = f"{location}: {body}" if location and body else body
    return text[:_EXCERPT_CAP]


def _vitest_observer_index(run_dir: Path, cwd: Path) -> dict[tuple[str, str], dict[str, Any]]:
    """Map (file, full-name fingerprint) -> observer entry, leniently.

    The observer reporter (vitest_reporter.mjs) writes skip notes and
    per-attempt states the built-in JSON report cannot carry. A missing,
    malformed or wrongly-shaped artifact simply joins nothing: ingest
    keeps exactly the rows it wrote before the reporter existed.
    Fingerprints reuse ``name_fingerprint`` over the reporter's full name
    (the same identity vtsummary stores as ``full_name_fingerprint``);
    a whitespace-collapsed ``>`` variant is registered too so separator
    drift across Vitest majors cannot silently unjoin every row.
    """
    try:
        raw: Any = json.loads(
            (run_dir / "native" / "vitest-observer.json").read_text(encoding="utf-8")
        )
    except (OSError, ValueError):
        return {}
    found: dict[tuple[str, str], dict[str, Any]] = {}
    if not isinstance(raw, list):
        return found
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            continue
        rel_file = _native_rel_file(entry.get("file"), cwd)
        if not rel_file:
            continue
        for variant in {name, re.sub(r"\s*>\s*", " > ", name)}:
            fingerprint = name_fingerprint(variant)
            found.setdefault((rel_file, fingerprint), entry)
            found.setdefault((Path(rel_file).name, fingerprint), entry)
    return found


def _vitest_attempt(unit: dict[str, Any], observer: dict[str, Any] | None = None) -> int:
    if observer is not None:
        attempts = observer.get("attempts")
        if isinstance(attempts, list) and attempts:
            return len(attempts)
    attempt = _ingest._int_or_none(unit.get("attempt"))
    if attempt is not None:
        return attempt
    attempts = unit.get("attempts")
    if isinstance(attempts, list):
        return len(attempts) or 1
    return _ingest._int_or_none(attempts) or 1


def _vitest_row(
    unit: dict[str, Any],
    excerpts: dict[tuple[str, str], str],
    cwd: Path,
    observer: dict[tuple[str, str], dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    nodeid = _ingest._str_or_none(unit.get("unit_key"))
    if nodeid is None:
        return None
    raw_status = str(unit.get("status") or "unknown").lower()
    outcome = _VITEST_OUTCOME.get(raw_status, raw_status)
    file = safe_location(unit.get("file"), cwd) or None
    line = _ingest._int_or_none(unit.get("line"))
    reason = _ingest._str_or_none(unit.get("reason_code")) or _VITEST_REASON_FALLBACK.get(
        outcome, "unknown"
    )
    signature: str | None = None
    sample: str | None = None
    observer_entry: dict[str, Any] | None = None
    fingerprint = _ingest._str_or_none(unit.get("full_name_fingerprint"))
    if observer is not None and fingerprint is not None and file is not None:
        observer_entry = observer.get((file, fingerprint)) or observer.get(
            (Path(file).name, fingerprint)
        )
    skip_reason: str | None = None
    if outcome == "skipped" and observer_entry is not None:
        note = observer_entry.get("note")
        if isinstance(note, str) and note.strip():
            skip_reason = _ingest._scrub_sample(note) or None
    if outcome == "failed":
        message = None
        if fingerprint is not None and file is not None:
            message = excerpts.get((file, fingerprint)) or excerpts.get(
                (Path(file).name, fingerprint)
            )
        excerpt = _vitest_excerpt(message, file or "", line) if message else ""
        if excerpt:
            scrubbed = _ingest._scrub_sample(excerpt)
            if scrubbed:
                signature, _normalized = _ingest.normalize_failure(excerpt)
                sample = scrubbed
    return {
        "nodeid": nodeid,
        "file": file,
        "line": line,
        "outcome": outcome,
        "reason_code": reason,
        "signature": signature,
        "sample": sample,
        "setup_ms": None,
        "call_ms": None,
        "teardown_ms": None,
        "total_ms": _ingest._int_or_none(unit.get("duration_ms")),
        "attempt": _vitest_attempt(unit, observer_entry),
        "skip_reason": skip_reason,
        "name_fingerprint": _ingest._str_or_none(unit.get("full_name_fingerprint")),
    }


def _vitest_rows(
    built: dict[str, Any] | None,
    excerpts: dict[tuple[str, str], str],
    cwd: Path,
    observer: dict[tuple[str, str], dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    units = (built or {}).get("units")
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    if not isinstance(units, list):
        return rows
    for unit in units:
        if not isinstance(unit, dict):
            continue
        row = _vitest_row(unit, excerpts, cwd, observer)
        if row is None or row["nodeid"] in seen:
            continue
        seen.add(row["nodeid"])
        rows.append(row)
    return rows
