"""Per-run folding for the visibility lake: events -> runs/test_results rows.

Kept apart from lake.py (schema, connection, span sync, pruning) so each
module carries one responsibility under the size ceiling. lake.py imports
``_ingest_conn`` and re-exports ``normalize_failure``; nothing here imports
lake.py.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

from .common import canonical
from .lake_vitest_ingest import ingest_vitest_run
from .schema import delete_sql
from .summary import build_summary, load_events, safe_location

_UUID_RE = re.compile(r"\b[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}\b")
_WIN_PATH_RE = re.compile(r"(?<![\w.:/])[A-Za-z]:\\(?:[^\s\\/'\"()\[\]]+\\)+([^\s\\/'\"()\[\]]+)")
_ABS_PATH_RE = re.compile(r"(?<![\w.:/])/(?:[^\s/'\"()\[\]]+/)+([^\s/'\"()\[\]]+)")
_TIME_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:ms|msec|milliseconds?|seconds?|secs?|s)\b", re.IGNORECASE
)
_HEX_PREFIX_RE = re.compile(r"\b0[xX][0-9a-fA-F]+\b")
_LONG_HEX_RE = re.compile(r"\b[0-9a-fA-F]{8,}\b")
_GROUPED_NUM_RE = re.compile(r"\b\d{1,3}(?:,\d{3})+(?:\.\d+)?\b")
_DECIMAL_RE = re.compile(r"\b\d+\.\d+\b")
_LONG_NUM_RE = re.compile(r"\b\d{4,}\b")
_FILE_URL_RE = re.compile(r"file://+(?:[^\s/'\"()\[\]]+/)+([^\s/'\"()\[\]]+)")
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{2,}(?:\.[A-Za-z0-9_-]{2,}){1,2}\b")
_GH_TOKEN_RE = re.compile(
    r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{8,}\b|\bgithub_pat_[A-Za-z0-9_]{8,}\b"
)
_SK_RE = re.compile(r"\bsk-[A-Za-z0-9_-]{8,}\b")
_BEARER_RE = re.compile(r"(?i)\bBearer\s+\S+")
_SECRET_KV_RE = re.compile(
    r"(?i)\b(password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|"
    r"auth[_-]?token|credentials?|private[_-]?key)\s*[:=]\s*\S+"
)

# Message bodies are bounded so only a short scrubbed prefix of any long
# prose (modeled item-body text) can survive into lake columns.
_BODY_CAP = 120


_SECRET_MARKERS = ("KEY", "SECRET", "TOKEN", "DATABASE")
_KNOB_PREFIXES = ("EDITION_", "CUT_", "MAX_", "TDT_")


def normalize_failure(text: str) -> tuple[str, str]:
    """Return ``(signature16hex, normalized)`` for a failure excerpt.

    Absolute paths collapse to their basename, UUIDs and hex ids become
    ``<hex>``, timings ``<time>``, grouped/decimal/long numbers ``<num>``;
    whitespace collapses and the result truncates to 120 chars, so only a
    short scrubbed prefix of any long message body survives. Two excerpts
    differing only in those volatile parts share a signature.
    """
    normalized = _redact_secrets(_scrub_paths(str(text or "")))
    normalized = _UUID_RE.sub("<hex>", normalized)
    normalized = _TIME_RE.sub("<time>", normalized)
    normalized = _HEX_PREFIX_RE.sub("<hex>", normalized)
    normalized = _LONG_HEX_RE.sub("<hex>", normalized)
    normalized = _GROUPED_NUM_RE.sub("<num>", normalized)
    normalized = _DECIMAL_RE.sub("<num>", normalized)
    normalized = _LONG_NUM_RE.sub("<num>", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()[:_BODY_CAP]
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16], normalized


def _scrub_paths(text: str) -> str:
    text = _FILE_URL_RE.sub(lambda match: match.group(1), text)
    text = _WIN_PATH_RE.sub(lambda match: match.group(1), text)
    return _ABS_PATH_RE.sub(lambda match: match.group(1), text)


def _redact_secrets(text: str) -> str:
    """Replace token-shaped strings (JWTs, gh*/sk-* keys, Bearer, key=value)."""
    text = _JWT_RE.sub("<redacted>", text)
    text = _GH_TOKEN_RE.sub("<redacted>", text)
    text = _SK_RE.sub("<redacted>", text)
    text = _BEARER_RE.sub("Bearer <redacted>", text)
    return _SECRET_KV_RE.sub(r"\1=<redacted>", text)


def _scrub_sample(text: str) -> str:
    scrubbed = _redact_secrets(_scrub_paths(str(text)))
    return re.sub(r"\s+", " ", scrubbed).strip()[:_BODY_CAP]


def _parse_ts(value: Any) -> datetime | None:
    """Parse an ISO timestamp into naive UTC for DuckDB TIMESTAMP columns."""
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        seconds = float(value) / 1000 if abs(float(value)) > 1e11 else float(value)
        parsed = datetime.fromtimestamp(seconds, tz=UTC)
    elif isinstance(value, str) and value:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(UTC).replace(tzinfo=None)
    return parsed


def _load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def _int_or_none(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    return None


def _str_or_none(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _dict_or_empty(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _bool_or_none(value: Any) -> bool | None:
    return value if isinstance(value, bool) else None


def _choose_summary(built: dict[str, Any] | None, published: dict[str, Any]) -> dict[str, Any]:
    """Prefer the rebuilt summary; fall back to a matching published claim."""
    if built and built.get("verdict") not in (None, "unknown"):
        return built
    if published.get("verdict") not in (None, "unknown"):
        published_digest = published.get("raw_digest")
        built_digest = (built or {}).get("raw_digest")
        if not published_digest or not built_digest or published_digest == built_digest:
            return published
    return built or published


_OUTCOME_RANK = {"passed": 1, "skipped": 2, "failed": 3}
_PHASE_FIELD = {"setup": "setup_ms", "call": "call_ms", "teardown": "teardown_ms"}
_PHASE_FIELD_US = {"setup": "setup_us", "call": "call_us", "teardown": "teardown_us"}


def _fold_test_results(events: list[dict[str, Any]], cwd: Path) -> list[dict[str, Any]]:
    """Fold raw events into one row per nodeid (durations/outcome/reason).

    This is per-test bookkeeping only; the run-level verdict and counts come
    from ``build_summary`` (or its published fallback) in the caller.
    """
    rows: dict[str, dict[str, Any]] = {}

    def row_for(nodeid: str) -> dict[str, Any]:
        return rows.setdefault(
            nodeid,
            {
                "nodeid": nodeid,
                "file": None,
                "line": None,
                "outcome": None,
                "reason_code": None,
                "_failed_reason": None,
                "_skip_reason": None,
                "_skip_reason_text": None,
                "_failure": None,
                "durations": {},
                "durations_us": {},
                "attempt": None,
            },
        )

    def note_location(row: dict[str, Any], payload: dict[str, Any]) -> None:
        if row["file"] is None and isinstance(payload.get("file"), str):
            row["file"] = safe_location(payload["file"], cwd)
        if row["line"] is None and isinstance(payload.get("line"), int):
            row["line"] = payload["line"]

    def note_attempt(row: dict[str, Any], event: dict[str, Any]) -> None:
        attempt = _int_or_none(event.get("attempt"))
        if attempt is not None:
            row["attempt"] = max(row["attempt"] or attempt, attempt)

    seen_phase_reports: set[tuple[Any, ...]] = set()
    seen_reporters: dict[tuple[Any, ...], Any] = {}
    for event in events:
        payload = event.get("payload")
        if not isinstance(payload, dict):
            continue
        nodeid = payload.get("nodeid")
        if not isinstance(nodeid, str) or not nodeid:
            continue
        kind = event.get("kind")
        row = row_for(nodeid)
        note_attempt(row, event)
        note_location(row, payload)
        if kind == "phase.end":
            # Duplicate reporters of ONE phase execution (same phase_id from
            # several pids) count once: the first report wins, repeats of the
            # same phase_id never re-add duration/outcome/failure.
            phase_id = event.get("phase_id")
            if phase_id is not None:
                report_key = (phase_id, nodeid, str(event.get("phase")))
                if report_key in seen_phase_reports:
                    continue
                seen_phase_reports.add(report_key)
            phase = event.get("phase")
            duration = _int_or_none(payload.get("duration_ms"))
            # Judge Nov28 shape: a second pid reports the SAME execution with
            # its own phase_id but identical node/phase/attempt/duration/
            # outcome. That is one execution reported twice - count it once.
            # (A repeat from the SAME pid is a separate report and still sums.)
            reporter_key = (
                nodeid,
                str(phase),
                event.get("attempt"),
                duration,
                str(payload.get("outcome")),
            )
            first_pid = seen_reporters.get(reporter_key)
            if first_pid is not None and event.get("pid") != first_pid:
                continue
            seen_reporters.setdefault(reporter_key, event.get("pid"))
            if phase in _PHASE_FIELD and duration is not None:
                field = _PHASE_FIELD[phase]
                row["durations"][field] = row["durations"].get(field, 0) + duration
            duration_us = _int_or_none(payload.get("duration_us"))
            if phase in _PHASE_FIELD_US and duration_us is not None:
                field_us = _PHASE_FIELD_US[phase]
                row["durations_us"][field_us] = row["durations_us"].get(field_us, 0) + duration_us
        if kind in {"phase.end", "outcome"}:
            if payload.get("outcome") == "failed":
                reason = _str_or_none(payload.get("reason_code"))
                row["_failed_reason"] = row["_failed_reason"] or reason
                if isinstance(payload.get("failure"), str) and payload["failure"]:
                    row["_failure"] = row["_failure"] or payload["failure"]
            if payload.get("outcome") == "skipped" and row["_skip_reason_text"] is None:
                # Re-scrub at ingest (events can come from any producer):
                # same path/secret scrub and 120-char bound as samples.
                raw_reason = _str_or_none(payload.get("skip_reason"))
                if raw_reason:
                    row["_skip_reason_text"] = _scrub_sample(raw_reason) or None
            if kind == "outcome":
                outcome = payload.get("outcome")
                if outcome in _OUTCOME_RANK:
                    current = row["outcome"]
                    if current is None or _OUTCOME_RANK[outcome] > _OUTCOME_RANK[current]:
                        row["outcome"] = outcome
                    if outcome == "skipped":
                        row["_skip_reason"] = _str_or_none(payload.get("reason_code"))

    folded: list[dict[str, Any]] = []
    for nodeid in sorted(rows):
        row = rows[nodeid]
        outcome = row["outcome"] or "unknown"
        if outcome == "failed":
            reason = row["_failed_reason"] or "assertion"
        elif outcome == "skipped":
            reason = row["_skip_reason"] or "skip"
        elif outcome == "passed":
            reason = "ok"
        else:
            reason = "unknown"
        durations = row["durations"]
        total = sum(durations.values()) if durations else None
        durations_us = row["durations_us"]
        total_us = sum(durations_us.values()) if durations_us else None
        failure = row["_failure"]
        if failure:
            signature, _normalized = normalize_failure(failure)
            sample = _scrub_sample(failure)
        elif outcome == "failed":
            where = f"{Path(row['file']).name if row['file'] else nodeid}"
            if row["line"] is not None:
                where += f":{row['line']}"
            sample = _scrub_sample(f"{reason} at {where}")
            signature, _normalized = normalize_failure(sample)
        else:
            signature, sample = None, None
        folded.append(
            {
                "nodeid": nodeid,
                "file": row["file"],
                "line": row["line"],
                "outcome": outcome,
                "reason_code": reason,
                "signature": signature,
                "sample": sample,
                "setup_ms": durations.get("setup_ms"),
                "call_ms": durations.get("call_ms"),
                "teardown_ms": durations.get("teardown_ms"),
                "total_ms": total,
                "total_us": total_us,
                "attempt": row["attempt"],
                "skip_reason": row["_skip_reason_text"] if outcome == "skipped" else None,
            }
        )
    return folded


def _result_row(run_id: str, row: dict[str, Any]) -> tuple[Any, ...]:
    return (
        run_id,
        row["nodeid"],
        row["file"],
        row["line"],
        row["outcome"],
        row["reason_code"],
        row["signature"],
        row["setup_ms"],
        row["call_ms"],
        row["teardown_ms"],
        row["total_ms"],
        row.get("total_us"),
        row["attempt"],
        row["skip_reason"],
        row.get("name_fingerprint"),
    )


def _runs_counts(chosen: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, int | None]:
    counts = chosen.get("counts") if isinstance(chosen.get("counts"), dict) else {}
    values: dict[str, int | None] = {
        key: _int_or_none(counts.get(key)) for key in ("passed", "failed", "skipped", "xfail")
    }
    if sum(value or 0 for value in values.values()) == 0 and rows:
        folded: dict[str, int] = {"passed": 0, "failed": 0, "skipped": 0, "xfail": 0}
        for row in rows:
            if row["outcome"] == "passed":
                folded["passed"] += 1
            elif row["outcome"] == "failed":
                folded["failed"] += 1
            elif row["outcome"] == "skipped":
                folded["xfail" if row["reason_code"] == "xfail" else "skipped"] += 1
        values = cast(dict[str, int | None], folded)
    return values


def _exit_code(
    chosen: dict[str, Any], manifest: dict[str, Any], events: list[dict[str, Any]]
) -> int | None:
    exit_code = _int_or_none(chosen.get("exit"))
    if exit_code is None:
        exit_code = _int_or_none(manifest.get("exit"))
    if exit_code is not None:
        return exit_code
    for event in reversed(events):
        payload = event.get("payload") if isinstance(event.get("payload"), dict) else {}
        if event.get("kind") in {"run.exit", "stage.end", "run.end"}:
            exit_code = _int_or_none(payload.get("exit"))
        elif event.get("kind") == "stage.exit":
            exit_code = _int_or_none(payload.get("pytest_exit"))
        if exit_code is not None:
            return exit_code
    return None


def _refresh_signatures(conn: Any, signatures: Any) -> None:
    """Recompute seen_count/first/last for many signatures in ONE grouped scan.

    Per-signature recounts full-scan test_results each time; at lake scale
    (400k rows, thousands of signatures) the grouped form is one pass.
    Signatures with no remaining rows are deleted.
    """
    wanted = sorted({sig for sig in signatures if sig})
    if not wanted:
        return
    found: dict[str, tuple[Any, Any, Any]] = {}
    for sig, count, first, last, lex_first, lex_last in conn.execute(
        "SELECT t.signature, COUNT(*), arg_min(r.run_id, r.started_at), "
        "arg_max(r.run_id, r.started_at), min(r.run_id), max(r.run_id) "
        "FROM test_results t JOIN runs r ON r.run_id = t.run_id "
        "WHERE t.signature IN ? GROUP BY t.signature",
        [wanted],
    ).fetchall():
        found[sig] = (count, first or lex_first, last or lex_last)
    for sig in wanted:
        if sig in found:
            count, first_run, last_run = found[sig]
            conn.execute(
                "UPDATE signatures SET seen_count = ?, first_run = ?, last_run = ? "
                "WHERE signature = ?",
                [count, first_run, last_run, sig],
            )
        else:
            conn.execute("DELETE FROM signatures WHERE signature = ?", [sig])


# Shared run-row plumbing for every ingestor: identity, stage/stamps and
# the env/git snapshot rows are runner-neutral; only the per-test rows
# differ (events fold for pytest/generic, summary units for vitest).


def _resolve_run_id(
    manifest: dict[str, Any], published: dict[str, Any], events: list[dict[str, Any]], run_dir: Path
) -> str:
    return str(
        manifest.get("run")
        or published.get("run")
        or next((e.get("run") for e in events if e.get("run")), None)
        or run_dir.name
    )


def _run_stage(
    chosen: dict[str, Any], manifest: dict[str, Any], events: list[dict[str, Any]]
) -> str:
    return str(
        chosen.get("stage")
        or manifest.get("stage")
        or next((e.get("stage") for e in events if e.get("stage")), None)
        or "unknown"
    )


def _run_stamps(
    manifest: dict[str, Any], events: list[dict[str, Any]]
) -> tuple[datetime | None, datetime | None]:
    stamps = [ts for ts in (_parse_ts(e.get("ts_utc")) for e in events) if ts]
    started = _parse_ts(manifest.get("started_utc") or manifest.get("started_at")) or (
        min(stamps) if stamps else None
    )
    finished = _parse_ts(manifest.get("finished_at") or manifest.get("ended_utc")) or (
        max(stamps) if stamps else None
    )
    return started, finished


def _env_git_rows(
    run_id: str, manifest: dict[str, Any], snapshot: dict[str, Any]
) -> tuple[tuple[Any, ...], tuple[Any, ...], dict[str, Any], dict[str, str | None] | None]:
    env_data = _dict_or_empty(snapshot.get("env"))
    env_extra = _dict_or_empty(env_data.get("extra"))
    git_data = _dict_or_empty(snapshot.get("git"))
    versions = _dict_or_empty(manifest.get("runner_versions"))
    knobs_raw = env_data.get("knobs")
    knobs_text = (
        canonical(knobs_raw) if isinstance(knobs_raw, dict) else _str_or_none(knobs_raw) or "{}"
    )
    env_row = (
        run_id,
        _str_or_none(env_data.get("python_version"))
        or _str_or_none(versions.get("python_version") or versions.get("python")),
        _str_or_none(env_data.get("pillow_version") or versions.get("pillow")),
        _str_or_none(env_data.get("platform")),
        _bool_or_none(env_data.get("corpus_present")),
        _bool_or_none(env_data.get("model_files_present")),
        knobs_text,
        canonical(env_extra) if env_extra else "{}",
    )
    git_row = (
        run_id,
        _str_or_none(git_data.get("sha") or manifest.get("git_sha")),
        _str_or_none(git_data.get("branch")),
        _bool_or_none(git_data.get("dirty")),
        _str_or_none(git_data.get("subject")),
        _parse_ts(git_data.get("committed_at")),
    )
    return env_row, git_row, env_extra, _recorded_overlay(git_data.get("worktree_blobs"))


def _recorded_overlay(raw: Any) -> dict[str, str | None] | None:
    """The run's recorded worktree content (``path -> blob``), or ``None`` when it recorded none.

    ``None`` is *not recorded* -- a run from before this field existed -- and the merge gate reads
    it as `unknown`. ``{}`` is ``the tree was clean``, which is a fact, so the two stay apart.
    """
    if not isinstance(raw, dict):
        return None
    return {
        str(path): (None if blob is None else str(blob)) for path, blob in raw.items() if str(path)
    }


def _signatures_for(rows: list[dict[str, Any]]) -> dict[str, tuple[str, str]]:
    signatures: dict[str, tuple[str, str]] = {}
    for row in rows:
        if row["signature"] and row["signature"] not in signatures:
            _sig, normalized = normalize_failure(row["sample"] or "")
            signatures[row["signature"]] = (normalized, row["sample"] or "")
    return signatures


def _write_run_tx(
    conn: Any,
    run_id: str,
    *,
    started: datetime | None,
    finished: datetime | None,
    stage: str,
    exit_code: int | None,
    verdict: str,
    counts: dict[str, int | None],
    host: str | None,
    rows: list[dict[str, Any]],
    env_row: tuple[Any, ...],
    git_row: tuple[Any, ...],
    signatures: dict[str, tuple[str, str]],
    worktree_blobs: dict[str, str | None] | None = None,
) -> None:
    """Write one run's runs/test_results/env/git/signatures rows in one tx."""
    conn.execute("BEGIN TRANSACTION")
    try:
        old_signatures = [
            found[0]
            for found in conn.execute(
                "SELECT DISTINCT signature FROM test_results "
                "WHERE run_id = ? AND signature IS NOT NULL",
                [run_id],
            ).fetchall()
        ]
        for delete in delete_sql("= ?").values():
            conn.execute(delete, [run_id])
        conn.execute(
            "INSERT INTO runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                run_id,
                started,
                finished,
                stage,
                exit_code,
                verdict,
                counts["passed"],
                counts["failed"],
                counts["skipped"],
                counts["xfail"],
                host,
            ),
        )
        if rows:
            conn.executemany(
                "INSERT INTO test_results (run_id, nodeid, file, line, outcome, reason_code, "
                "signature, setup_ms, call_ms, teardown_ms, total_ms, total_us, "
                "attempt, skip_reason, name_fingerprint) VALUES (?, ?, ?, ?, ?, ?, ?, ?, "
                "?, ?, ?, ?, ?, ?, ?)",
                [_result_row(run_id, row) for row in rows],
            )
        conn.execute("INSERT INTO env_snapshots VALUES (?, ?, ?, ?, ?, ?, ?, ?)", list(env_row))
        conn.execute("INSERT INTO git_snapshots VALUES (?, ?, ?, ?, ?, ?)", list(git_row))
        if worktree_blobs:
            conn.executemany(
                "INSERT INTO run_blobs (run_id, path, blob) VALUES (?, ?, ?)",
                [(run_id, path, blob) for path, blob in sorted(worktree_blobs.items())],
            )
        for signature, (normalized, sample) in signatures.items():
            conn.execute(
                """INSERT INTO signatures VALUES (?, ?, ?, ?, ?, 0)
                   ON CONFLICT (signature) DO NOTHING""",
                [signature, normalized, sample, run_id, run_id],
            )
        _refresh_signatures(conn, [*old_signatures, *signatures])
        conn.execute("COMMIT")
    except Exception:
        with suppress(Exception):
            conn.execute("ROLLBACK")
        raise


def ingest_events_run(run_dir: Path, manifest: dict[str, Any], conn: Any) -> str | None:
    """Generic ingestor: fold one run's events.jsonl into the lake (one tx).

    The verdict/counts come from ``build_summary`` (or its published-summary
    fallback); events fold only into per-test rows. Returns the run_id, or
    ``None`` when the dir has neither events nor a manifest. Custom runners
    register their own callable with this signature in ``INGESTORS``.
    """
    events, _issues = load_events(run_dir / "events.jsonl")
    if not events and not manifest:
        return None
    published = _load_json(run_dir / "summary.json")
    snapshot = _load_json(run_dir / "snapshot.json")
    cwd = Path.cwd()

    run_id = _resolve_run_id(manifest, published, events, run_dir)

    built: dict[str, Any] | None = None
    try:
        built = build_summary(run_dir, cwd=cwd, require_published=False)
    except Exception:
        built = None
    chosen = _choose_summary(built, published)
    rows = _fold_test_results(events, cwd)
    counts = _runs_counts(chosen, rows)

    stage = _run_stage(chosen, manifest, events)
    started, finished = _run_stamps(manifest, events)
    env_row, git_row, env_extra, worktree_blobs = _env_git_rows(run_id, manifest, snapshot)
    signatures = _signatures_for(rows)

    _write_run_tx(
        conn,
        run_id,
        started=started,
        finished=finished,
        stage=stage,
        exit_code=_exit_code(chosen, manifest, events),
        verdict=_str_or_none(chosen.get("verdict")) or "unknown",
        counts=counts,
        host=_str_or_none(env_extra.get("hostname")),
        rows=rows,
        env_row=env_row,
        git_row=git_row,
        worktree_blobs=worktree_blobs,
        signatures=signatures,
    )
    return run_id


# Ingestor registry: manifest runner/source kind -> ingestor callable
# (run_dir, manifest, conn) -> run_id | None, writing that run's rows in one
# transaction. Adding a runner (playwright/custom) = registering one entry
# here plus its normalizer; existing ingestors stay untouched and unknown
# kinds fall back to the generic events.jsonl ingestor.
INGESTORS: dict[str, Callable[[Path, dict[str, Any], Any], str | None]] = {
    "generic": ingest_events_run,
    "pytest": ingest_events_run,
    "vitest": ingest_vitest_run,
}


def _runner_key(manifest: dict[str, Any]) -> str:
    for field in ("runner", "source", "runner_kind"):
        value = manifest.get(field)
        if isinstance(value, str) and value:
            return value
    return "generic"


def _ingest_conn(conn: Any, run_dir: Path) -> str | None:
    """Dispatch one run dir to its registered ingestor (generic default)."""
    manifest = _load_json(run_dir / "manifest.json")
    ingestor = INGESTORS.get(_runner_key(manifest), INGESTORS["generic"])
    return ingestor(run_dir, manifest, conn)
