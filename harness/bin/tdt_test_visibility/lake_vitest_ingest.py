"""Vitest folding for the visibility lake: summary units -> lake rows.

Split from lake_ingest (scrubbing primitives, the events fold, the shared
one-transaction run writer) so each module carries one responsibility
under the size ceiling. Shared helpers are reached through the
lake_ingest module object at call time, so lake_ingest's registry can
import this module at the top without an import cycle.

Nightly file-level coverage (``TDT_COVERAGE_NIGHTLY=1`` parity with the
pytest collector): the observer does not wrap frontend runs yet, so the
nightly invocation is, from ``frontend/`` with the run dir as cwd context:
``vitest run --coverage --coverage.reporter=json
--coverage.reportsDirectory=<run-dir>/native/coverage``. Ingest then
reads ``native/coverage/coverage-final.json`` from the run dir.
"""

from __future__ import annotations

import json
import os
import re
import sys
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import lake_ingest as _ingest
from .common import digest_file
from .coverage_collect import compress_lines
from .summary import build_summary, load_events, safe_location
from .vitest import name_fingerprint

# ---------------------------------------------------------------------------
# Vitest ingestor: summary units are the source of truth; the native JSON
# is re-read only for bounded, scrubbed failure excerpts (lake-only).
# ---------------------------------------------------------------------------
_VITEST_OUTCOME = {"passed": "passed", "failed": "failed", "skipped": "skipped"}
_VITEST_REASON_FALLBACK = {"passed": "ok", "failed": "assertion", "skipped": "skip"}
# Failure bodies stay fingerprint-only in the summary; the lake keeps the
# same bounds as the pytest plugin excerpt (body <=120, total <=500).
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
    body = re.sub(r"\s+", " ", _ingest._redact_secrets(_ingest._scrub_paths(body_source))).strip()[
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
    # Observer attempts are the only per-attempt truth Vitest exposes;
    # an absent/empty observer array falls back to the summary fields.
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
    # Explicit lake outcomes; anything else (todo, flaky, not_run,
    # still_running, unknown, ...) passes through lowercased.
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
        # Re-scrubbed at ingest (<=120) exactly like the pytest lane, so a
        # reporter-side truncation can never widen what the lake stores.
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


# ---------------------------------------------------------------------------
# Vitest nightly coverage: aggregate coverage-final.json -> file-level rows.
# The v8/istanbul report has no per-test attribution (one entry per source
# file), so every test file in the run is credited with every covered
# source: nodeid=<test-file relpath> (== test_results.file). That over-
# selects (never under-selects); the selector expands file -> its tests.
# ---------------------------------------------------------------------------
_VITEST_SOURCE_PREFIX = "frontend/src/"
_VITEST_TEST_FILE_RE = re.compile(r"\.(test|spec)\.[^/]+$")


def _vitest_coverage_rel_source(raw: Any, cwd: Path) -> str | None:
    """Repo-relative frontend source path for a coverage key, or None."""
    if not isinstance(raw, str) or not raw:
        return None
    path = Path(raw)
    if path.is_absolute():
        try:
            relative = path.resolve().relative_to(cwd.resolve())
        except ValueError:
            return None
    else:
        relative = Path(os.path.normpath(raw))
        if relative.as_posix().startswith("../") or relative.as_posix() == "..":
            return None
    posix = relative.as_posix()
    if not posix.startswith(_VITEST_SOURCE_PREFIX):
        return None
    if _VITEST_TEST_FILE_RE.search(posix):
        return None
    return posix


def _vitest_executed_lines(entry: Any) -> set[int] | None:
    """Executed lines from one istanbul entry; None when the entry is malformed.

    A statement counts as executed when its ``s`` count is > 0; it then
    contributes its whole ``statementMap`` line span (start..end inclusive).
    """
    if not isinstance(entry, dict):
        return None
    statement_map = entry.get("statementMap")
    counts = entry.get("s")
    if not isinstance(statement_map, dict) or not isinstance(counts, dict):
        return None
    lines: set[int] = set()
    for sid, stmt in statement_map.items():
        count = _ingest._int_or_none(counts.get(sid, 0))
        if count is None:
            return None
        if count <= 0:
            continue
        if not isinstance(stmt, dict):
            return None
        start, end = stmt.get("start"), stmt.get("end")
        if not isinstance(start, dict) or not isinstance(end, dict):
            return None
        lo = _ingest._int_or_none(start.get("line"))
        hi = _ingest._int_or_none(end.get("line"))
        if lo is None or hi is None or lo < 1 or hi < lo:
            return None
        lines.update(range(lo, hi + 1))
    return lines


def ingest_vitest_coverage_data(
    conn: Any,
    run_dir: Path,
    run_id: str,
    *,
    cwd: Path,
    test_files: list[str],
) -> dict[str, Any]:
    """Fold one run's ``native/coverage/coverage-final.json`` into the lake.

    Mirrors the pytest ingestor: ``parsed`` counts coverage files read
    (0/1 here), ``failed`` counts an unreadable file plus malformed
    entries; ``ok`` is True only when the file parsed and nothing failed.
    ``skipped`` counts distinct source entries excluded by the
    frontend/src (non-test) filter or with no executed statements.
    Partial data still lands its good rows with ``ok=False``. No coverage
    file is not an attempt: no ``coverage_runs`` row. Re-ingesting a run
    replaces its previous vitest coverage rows (idempotent).
    """
    run_dir = Path(run_dir)
    cwd = Path(cwd)
    summary: dict[str, Any] = {
        "run_id": run_id,
        "ok": False,
        "parsed": 0,
        "failed": 0,
        "rows": 0,
        "nodeids": 0,
        "skipped": 0,
        "runner": "vitest",
    }
    path = run_dir / "native" / "coverage" / "coverage-final.json"
    if not path.is_file():
        return summary
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = None
    merged: dict[str, set[int]] = {}
    skipped: set[str] = set()
    if not isinstance(data, dict):
        summary["failed"] = 1
    else:
        summary["parsed"] = 1
        for raw_key, entry in data.items():
            relative = _vitest_coverage_rel_source(
                entry.get("path") if isinstance(entry, dict) else None, cwd
            ) or _vitest_coverage_rel_source(raw_key, cwd)
            if relative is None:
                skipped.add(str(raw_key))
                continue
            lines = _vitest_executed_lines(entry)
            if lines is None:
                summary["failed"] += 1
                continue
            if not lines:
                skipped.add(relative)
                continue
            merged.setdefault(relative, set()).update(lines)
    summary["skipped"] = len(skipped)
    summary["ok"] = summary["parsed"] >= 1 and summary["failed"] == 0

    sha_cache: dict[str, str | None] = {}

    def sha_for(relative: str) -> str | None:
        if relative not in sha_cache:
            source = cwd / relative
            sha_cache[relative] = digest_file(source) if source.is_file() else None
        return sha_cache[relative]

    files = sorted({f for f in test_files if isinstance(f, str) and f})
    rows = [
        (
            run_id,
            nodeid,
            source_file,
            compress_lines(merged[source_file]),
            sha_for(source_file),
            "vitest",
        )
        for nodeid in files
        for source_file in sorted(merged)
    ]
    summary["rows"] = len(rows)
    summary["nodeids"] = len(files) if merged else 0
    collected_at = datetime.now(UTC).replace(tzinfo=None)
    conn.execute("BEGIN TRANSACTION")
    try:
        conn.execute(
            "DELETE FROM test_coverage WHERE run_id = ? AND runner = 'vitest'",
            [run_id],
        )
        if rows:
            conn.executemany(
                "INSERT INTO test_coverage"
                " (run_id, nodeid, source_file, line_ranges, sha, runner)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                rows,
            )
        conn.execute(
            "INSERT INTO coverage_runs (run_id, ok, collected_at, runner)"
            " VALUES (?, ?, ?, 'vitest') "
            "ON CONFLICT (run_id) DO UPDATE SET ok = excluded.ok, "
            "collected_at = excluded.collected_at, runner = excluded.runner",
            [run_id, bool(summary["ok"]), collected_at],
        )
        conn.execute("COMMIT")
    except Exception:
        with suppress(Exception):
            conn.execute("ROLLBACK")
        raise
    return summary


def ingest_vitest_run(run_dir: Path, manifest: dict[str, Any], conn: Any) -> str | None:
    """Vitest ingestor: fold one run's summary units into the lake (one tx).

    Identity/outcome/duration come from ``build_summary``'s vitest branch
    (``unit_key`` -> nodeid, ``full_name_fingerprint`` -> name_fingerprint,
    ``duration_ms`` -> total_ms; phase durations are NULL). Failure
    excerpts are re-read from ``native/vitest.json`` and scrubbed here;
    the summary itself stays fingerprint-only.
    """
    events, _issues = load_events(run_dir / "events.jsonl")
    if not events and not manifest:
        return None
    published = _ingest._load_json(run_dir / "summary.json")
    snapshot = _ingest._load_json(run_dir / "snapshot.json")
    cwd = Path.cwd()
    run_id = _ingest._resolve_run_id(manifest, published, events, run_dir)
    built: dict[str, Any] | None = None
    try:
        built = build_summary(run_dir, cwd=cwd, require_published=False)
    except Exception:
        built = None
    chosen = _ingest._choose_summary(built, published)
    rows = _vitest_rows(
        built,
        _vitest_failure_excerpts(run_dir, cwd),
        cwd,
        _vitest_observer_index(run_dir, cwd),
    )
    counts = _ingest._runs_counts(chosen, rows)
    stage = _ingest._run_stage(chosen, manifest, events)
    started, finished = _ingest._run_stamps(manifest, events)
    env_row, git_row, env_extra = _ingest._env_git_rows(run_id, manifest, snapshot)
    _ingest._write_run_tx(
        conn,
        run_id,
        started=started,
        finished=finished,
        stage=stage,
        exit_code=_ingest._exit_code(chosen, manifest, events),
        verdict=_ingest._str_or_none(chosen.get("verdict")) or "unknown",
        counts=counts,
        host=_ingest._str_or_none(env_extra.get("hostname")),
        rows=rows,
        env_row=env_row,
        git_row=git_row,
        signatures=_ingest._signatures_for(rows),
    )
    # Nightly file-level coverage rides along best-effort (its own tx): a
    # coverage failure never un-writes the run rows above.
    if (run_dir / "native" / "coverage" / "coverage-final.json").is_file():
        test_files = sorted({str(row["file"]) for row in rows if row.get("file")})
        try:
            ingest_vitest_coverage_data(conn, run_dir, run_id, cwd=cwd, test_files=test_files)
        except Exception as exc:
            print(
                f"visibility: vitest coverage ingest failed for {run_dir.name}: "
                f"{type(exc).__name__}: {exc}",
                file=sys.stderr,
            )
    return run_id
