"""DuckDB lake for observed test runs: one queryable file beside the runs.

The lake lives at ``run_root().parent / "visibility.duckdb"`` so every
``TDT_VISIBILITY_HOME`` gets its own lake. DuckDB is imported lazily inside
the functions that open a database: importing this module (the runner's
snapshot path does) stays stdlib-only and never slows or risks a test run.

Ingest reuses ``summary.build_summary`` for the verdict/counts/exit of a run
and folds events only into per-test rows; it never re-derives a verdict. When
the rebuilt summary is ``unknown`` (for example a run whose native report is
gone) but a published ``summary.json`` with a non-unknown verdict and a
matching (or absent) ``raw_digest`` exists, the published claim is used.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from . import route_map
from .common import TOOL_DIR, run_root, write_json
from .coverage_collect import discover_data_files, ingest_coverage_data
from .federation import merge_lake_file
from .lake_churn import ingest_churn
from .lake_ingest import (
    _RUN_DELETE_IN_SQL,
    INGESTORS,
    _ingest_conn,
    _load_json,
    _parse_ts,
    _refresh_signatures,
    normalize_failure,
)
from .runner_common import PROBES, build_snapshot, write_snapshot

__all__ = [
    "INGESTORS",
    "PROBES",
    "SCHEMA",
    "build_snapshot",
    "connect",
    "coverage_completeness",
    "ensure_schema",
    "ingest_all_pending",
    "ingest_churn",
    "ingest_coverage",
    "ingest_run",
    "lake_path",
    "merge_lake_file",
    "normalize_failure",
    "prune_lake",
    "record_report_usage",
    "sync_spans",
    "write_snapshot",
]

REPO_ROOT = TOOL_DIR.parents[1]

SCHEMA = (
    "CREATE TABLE IF NOT EXISTS runs (run_id VARCHAR PRIMARY KEY, started_at TIMESTAMP,"
    " finished_at TIMESTAMP, stage VARCHAR, exit_code INTEGER, verdict VARCHAR,"
    " passed INTEGER, failed INTEGER, skipped INTEGER, xfail INTEGER, host VARCHAR)",
    "CREATE TABLE IF NOT EXISTS test_results (run_id VARCHAR, nodeid VARCHAR, file VARCHAR,"
    " line INTEGER, outcome VARCHAR, reason_code VARCHAR, signature VARCHAR,"
    " setup_ms BIGINT, call_ms BIGINT, teardown_ms BIGINT, total_ms BIGINT, total_us BIGINT,"
    " attempt INTEGER, skip_reason VARCHAR, name_fingerprint VARCHAR,"
    " PRIMARY KEY (run_id, nodeid))",
    # Additive migration: pre-skip_reason lakes gain the column in place
    # (rows keep NULL, which the census coalesces back to reason_code).
    "ALTER TABLE test_results ADD COLUMN IF NOT EXISTS skip_reason VARCHAR",
    # Additive migration: the durable per-test identity for runners whose
    # nodeid embeds volatile location (vitest unit_key); NULL on old rows.
    "ALTER TABLE test_results ADD COLUMN IF NOT EXISTS name_fingerprint VARCHAR",
    # Additive migration: microsecond total (sub-ms tests truncate to 0 in
    # total_ms); NULL on old/vitest rows, reports coalesce back to total_ms.
    "ALTER TABLE test_results ADD COLUMN IF NOT EXISTS total_us BIGINT",
    "CREATE TABLE IF NOT EXISTS signatures (signature VARCHAR PRIMARY KEY, normalized VARCHAR,"
    " sample VARCHAR, first_run VARCHAR, last_run VARCHAR, seen_count BIGINT)",
    "CREATE TABLE IF NOT EXISTS env_snapshots (run_id VARCHAR PRIMARY KEY,"
    " python_version VARCHAR, pillow_version VARCHAR, platform VARCHAR,"
    " corpus_present BOOLEAN, model_files_present BOOLEAN, knobs VARCHAR, extra VARCHAR)",
    "CREATE TABLE IF NOT EXISTS git_snapshots (run_id VARCHAR PRIMARY KEY, sha VARCHAR,"
    " branch VARCHAR, dirty BOOLEAN, subject VARCHAR, committed_at TIMESTAMP)",
    "CREATE TABLE IF NOT EXISTS spans (job_id VARCHAR, stage VARCHAR, duration_ms BIGINT,"
    " outcome VARCHAR, source_id VARCHAR, ended_unix_ms BIGINT,"
    " PRIMARY KEY (job_id, stage, ended_unix_ms))",
    # Product runtime spans: one row per HTTP request, written by the API when
    # TDT_PERFORMANCE_DIR is set (the worker's job spans share this lake but
    # have no route or status). `route` is the template, never a raw path, so a
    # group-by answers "which route" instead of "which request".
    "CREATE TABLE IF NOT EXISTS product_spans (span_id VARCHAR, method VARCHAR,"
    " route VARCHAR, status INTEGER, duration_ms DOUBLE, query_count BIGINT,"
    " rows_returned BIGINT, response_bytes BIGINT, ended_unix_ms BIGINT,"
    " PRIMARY KEY (span_id, ended_unix_ms))",
    "CREATE INDEX IF NOT EXISTS product_spans_route_idx ON product_spans (route, ended_unix_ms)",
    # Route ownership: the path template -> handler module key that joins the
    # product's spans to the coverage tables. Derived from the FastAPI app at
    # ingest (route_map.py) and replaced wholesale, so reports stay pure SQL and
    # `observe sql` can reproduce the join by hand.
    "CREATE TABLE IF NOT EXISTS route_owners (route VARCHAR, method VARCHAR,"
    " source_file VARCHAR, PRIMARY KEY (route, method))",
    "CREATE TABLE IF NOT EXISTS friction_filed (signature VARCHAR PRIMARY KEY,"
    " filed_at TIMESTAMP, note VARCHAR)",
    "CREATE INDEX IF NOT EXISTS runs_started_at_idx ON runs (started_at)",
    # Nightly per-test coverage (TDT_COVERAGE_NIGHTLY): one row per
    # (run, nodeid, source file); line_ranges is the flattened
    # [start, end, ...] compression of the executed line numbers and sha
    # is the source file's content digest at ingest (NULL when the file
    # no longer exists). coverage_runs is the completeness marker: a row
    # exists only when worker data files were discovered for the run.
    # runner distinguishes the two producers sharing these tables: 'pytest'
    # rows carry per-test nodeids, 'vitest' rows carry test-file nodeids
    # (file-level aggregate coverage). Rows written before this column
    # existed keep runner NULL, which readers treat as legacy 'pytest'.
    "CREATE TABLE IF NOT EXISTS test_coverage (run_id VARCHAR, nodeid VARCHAR,"
    " source_file VARCHAR, line_ranges INTEGER[], sha VARCHAR, runner VARCHAR,"
    " PRIMARY KEY (run_id, nodeid, source_file))",
    "ALTER TABLE test_coverage ADD COLUMN IF NOT EXISTS runner VARCHAR",
    "CREATE INDEX IF NOT EXISTS test_coverage_run_idx ON test_coverage (run_id)",
    "CREATE INDEX IF NOT EXISTS test_coverage_source_idx ON test_coverage (source_file)",
    "CREATE TABLE IF NOT EXISTS coverage_runs (run_id VARCHAR PRIMARY KEY,"
    " ok BOOLEAN, collected_at TIMESTAMP, runner VARCHAR)",
    "ALTER TABLE coverage_runs ADD COLUMN IF NOT EXISTS runner VARCHAR",
    # Churn: one row per path in the window, refreshed by `ingest_churn`
    # (delete-then-insert; a materialised view, so history is not this
    # table's job). last_sha/last_at name the newest commit touching the
    # path, which is the second question a reader asks after a high count.
    # The report multiplies it with coverage; `ingest_churn` is the only
    # writer.
    "CREATE TABLE IF NOT EXISTS file_churn (source_file VARCHAR PRIMARY KEY,"
    " commits BIGINT, last_sha VARCHAR, last_at TIMESTAMP)",
    # Shadow-mode selection log (phase 4 step 2): one row per recorded
    # `observe affected --record`. reasons[i] is the ';'-joined reason list
    # for selected_nodeids[i] (parallel arrays keep the row flat).
    # escaped_* stay NULL until compute_escapes scores later runs.
    "CREATE TABLE IF NOT EXISTS selection_runs (run_id VARCHAR, pr VARCHAR,"
    " base_sha VARCHAR, head_sha VARCHAR, selected_nodeids VARCHAR[],"
    " reasons VARCHAR[], changed_files VARCHAR[], mode VARCHAR,"
    " escaped_nodeids VARCHAR[], escaped_signatures VARCHAR[],"
    " created_at TIMESTAMP, PRIMARY KEY (run_id, pr))",
    "CREATE INDEX IF NOT EXISTS selection_runs_pr_idx ON selection_runs (pr)",
    # Report/route usage telemetry: one append row per executed report,
    # sql, affected or agent-loop route (recorded best-effort by cli;
    # names only, never the sql text or params). Interrogate with
    # `observe sql "SELECT surface, name, COUNT(*) AS n FROM report_usage
    # GROUP BY surface, name ORDER BY n DESC"` before pruning a surface.
    "CREATE TABLE IF NOT EXISTS report_usage (invoked_at TIMESTAMP, surface VARCHAR,"
    " name VARCHAR, via VARCHAR)",
    "CREATE INDEX IF NOT EXISTS report_usage_name_idx ON report_usage (name)",
)


_SOURCE_FILES = (
    "events.jsonl",
    "manifest.json",
    "summary.json",
    "snapshot.json",
    # Vitest failure excerpts are re-read from the native JSON at ingest,
    # so a late-arriving report must re-open an otherwise unchanged run.
    "native/vitest.json",
    # Vitest nightly coverage is ingested from the aggregate v8 report;
    # a late-arriving file must likewise re-open the run.
    "native/coverage/coverage-final.json",
    # The observer reporter's skip notes / attempt arrays join vitest rows
    # at ingest; a late arrival must re-open the run to land its join.
    "native/vitest-observer.json",
)
_SPAN_COLUMNS = ("job_id", "stage", "duration_ms", "outcome", "source_id", "ended_unix_ms")
_PRODUCT_SPAN_COLUMNS = (
    "span_id",
    "method",
    "route",
    "status",
    "duration_ms",
    "query_count",
    "rows_returned",
    "response_bytes",
    "ended_unix_ms",
)
#: Span table -> the watermark key that keeps re-ingest incremental by name.
_SPAN_TABLES: dict[str, tuple[tuple[str, ...], str]] = {
    "spans": (_SPAN_COLUMNS, "_spans_max_ended_unix_ms"),
    "product_spans": (_PRODUCT_SPAN_COLUMNS, "_product_spans_max_ended_unix_ms"),
}


def lake_path() -> Path:
    return run_root().parent / "visibility.duckdb"


def connect(read_only: bool = False) -> Any:
    """Open the lake, creating the schema on a writable connect.

    A read-only connect against a missing lake returns an empty in-memory
    lake with the schema and never touches disk, so reports get zero rows
    instead of a crash before the first ingest.
    """
    import duckdb

    path = lake_path()
    if read_only and not path.is_file():
        conn = duckdb.connect(":memory:")
        ensure_schema(conn)
        return conn
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect(str(path), read_only=read_only)
    if not read_only:
        ensure_schema(conn)
    return conn


def ensure_schema(conn: Any) -> None:
    for statement in SCHEMA:
        conn.execute(statement)


def record_report_usage(surface: str, name: str, via: str = "cli") -> None:
    """Best-effort: append one report_usage row; never raises.

    A missing lake file is skipped silently (recording must not create a
    lake for a read-only command), and any open/write failure — locked,
    corrupt, read-only — is swallowed so telemetry can never fail the
    command that was being observed. ``invoked_at`` is naive UTC,
    matching the other TIMESTAMP columns' convention (see prune_lake).
    """
    with suppress(Exception):
        if not lake_path().is_file():
            return
        conn = connect()
        try:
            conn.execute(
                "INSERT INTO report_usage (invoked_at, surface, name, via) VALUES (?, ?, ?, ?)",
                [datetime.now(UTC).replace(tzinfo=None), surface, name, via],
            )
        finally:
            conn.close()


def _has_run_sources(run_dir: Path) -> bool:
    return (run_dir / "events.jsonl").is_file() or (run_dir / "manifest.json").is_file()


# The run-start snapshot writer lives in runner_common (the runner-facing
# owner); it is re-exported here because the lake is its consumer.
# --------------------------------------------------------------------------
# Ingest
# --------------------------------------------------------------------------


def _fingerprint_run(run_dir: Path) -> str:
    """Cheap change key per source file: name + size + mtime_ns (or missing).

    Statting keeps a no-op ``ingest_all_pending()`` near-instant at lake
    scale; a same-size same-mtime rewrite is the accepted miss.
    """
    hasher = hashlib.sha256()
    for name in _SOURCE_FILES:
        hasher.update(name.encode("utf-8"))
        path = run_dir / name
        if path.is_file():
            stat = path.stat()
            hasher.update(f"\0{stat.st_size}:{stat.st_mtime_ns}\0".encode())
        else:
            hasher.update(b"\0missing\0")
    # Coverage worker files land before first ingest in the normal flow,
    # but fingerprinting them too lets a late-arriving data file re-open
    # an otherwise unchanged run just for coverage.
    cov_dir = run_dir / "coverage"
    if cov_dir.is_dir():
        for path in sorted(cov_dir.glob("data-*")):
            if path.is_file():
                stat = path.stat()
                hasher.update(
                    f"\0coverage/{path.name}:{stat.st_size}:{stat.st_mtime_ns}\0".encode()
                )
    return hasher.hexdigest()


def _load_ingest_index() -> dict[str, Any]:
    path = lake_path()
    return _load_json(path.with_name(path.name + ".ingest-index.json"))


def _save_ingest_index(index: dict[str, Any]) -> None:
    path = lake_path()
    with suppress(OSError):
        write_json(path.with_name(path.name + ".ingest-index.json"), index)


def _peek_run_id(run_dir: Path) -> str:
    for name in ("manifest.json", "summary.json"):
        run = _load_json(run_dir / name).get("run")
        if isinstance(run, str) and run:
            return run
    events_path = run_dir / "events.jsonl"
    if events_path.is_file():
        with suppress(OSError):
            for line in events_path.read_text(encoding="utf-8").splitlines():
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                if isinstance(event, dict) and isinstance(event.get("run"), str):
                    return event["run"]
    return run_dir.name


def ingest_run(run_dir: Path) -> str | None:
    """Ingest one run dir idempotently; ``None`` when it has no events/manifest."""
    run_dir = Path(run_dir)
    if not _has_run_sources(run_dir):
        return None
    conn = connect()
    try:
        run_id = _ingest_conn(conn, run_dir)
    finally:
        conn.close()
    if run_id:
        _ingest_coverage_best_effort(run_dir, run_id)
        index = _load_ingest_index()
        index[run_id] = _fingerprint_run(run_dir)
        _save_ingest_index(index)
    return run_id


def _coverage_ingest(conn: Any, run_dir: Path, run_id: str) -> dict[str, Any]:
    """Seam for tests: fold one run's coverage data on an open connection."""
    return ingest_coverage_data(conn, run_dir, run_id, repo_root=REPO_ROOT)


def _ingest_coverage_best_effort(run_dir: Path, run_id: str) -> None:
    """Ingest coverage on its own connection; logged, never raised."""
    if not discover_data_files(run_dir):
        return
    try:
        own = connect()
        try:
            _coverage_ingest(own, run_dir, run_id)
        finally:
            own.close()
    except Exception as exc:
        print(
            f"visibility: coverage ingest failed for {run_dir.name}: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )


def ingest_coverage(
    run_dir: Path,
    conn: Any = None,
    *,
    repo_root: Path | None = None,
    coverage_module: Any = None,
) -> dict[str, Any]:
    """Ingest one run dir's nightly coverage worker files into the lake.

    Returns the per-run summary (``ok``, ``parsed``/``failed`` file counts,
    ``rows``/``nodeids`` written, ``skipped`` rejected source pairs). With
    no data files the summary reports ``ok=False, parsed=0`` and writes
    nothing. ``coverage_module`` is injectable for tests; production loads
    the lazily imported ``coverage`` package.
    """
    run_dir = Path(run_dir)
    root = Path(repo_root) if repo_root is not None else REPO_ROOT
    run_id = _peek_run_id(run_dir)
    if conn is not None:
        return ingest_coverage_data(conn, run_dir, run_id, repo_root=root, module=coverage_module)
    own = connect()
    try:
        return ingest_coverage_data(own, run_dir, run_id, repo_root=root, module=coverage_module)
    finally:
        own.close()


def coverage_completeness(conn: Any) -> dict[str, Any]:
    """Coverage totals plus the latest collected run's nodeid coverage.

    ``latest_nodeids_total`` counts that run's ``test_results`` rows, so
    callers can see what share of the run has at least one source row. The
    latest run branches on runner: pytest nodeids live in
    ``test_results.nodeid``, but vitest coverage nodeids are test *files*,
    so a vitest run's denominator is its distinct ``test_results.file``
    count. Totals span both runners; ``latest_runner`` names the latest
    run's producer (NULL on legacy rows reads as 'pytest').
    """
    attempted, ok_runs = conn.execute(
        "SELECT COUNT(*), COUNT(*) FILTER (ok) FROM coverage_runs"
    ).fetchone()
    total_rows, total_nodeids = conn.execute(
        "SELECT COUNT(*), COUNT(DISTINCT nodeid) FROM test_coverage"
    ).fetchone()
    try:
        latest = conn.execute(
            "SELECT run_id, ok, runner FROM coverage_runs "
            "ORDER BY (collected_at IS NULL), collected_at DESC, run_id DESC LIMIT 1"
        ).fetchone()
    except Exception:  # pre-runner lake opened read-only (no ensure_schema)
        latest = conn.execute(
            "SELECT run_id, ok, NULL FROM coverage_runs "
            "ORDER BY (collected_at IS NULL), collected_at DESC, run_id DESC LIMIT 1"
        ).fetchone()
    result: dict[str, Any] = {
        "attempted_runs": int(attempted),
        "ok_runs": int(ok_runs),
        "failed_runs": int(attempted) - int(ok_runs),
        "total_rows": int(total_rows),
        "total_nodeids_with_coverage": int(total_nodeids),
        "latest_run_id": None,
        "latest_ok": None,
        "latest_rows": 0,
        "latest_nodeids_with_coverage": 0,
        "latest_nodeids_total": 0,
        "latest_runner": None,
    }
    if latest is not None:
        latest_run_id, latest_ok, latest_runner_raw = latest
        latest_runner = latest_runner_raw or "pytest"
        latest_rows, latest_nodeids = conn.execute(
            "SELECT COUNT(*), COUNT(DISTINCT nodeid) FROM test_coverage WHERE run_id = ?",
            [latest_run_id],
        ).fetchone()
        if latest_runner == "vitest":
            latest_total = conn.execute(
                "SELECT COUNT(DISTINCT file) FROM test_results "
                "WHERE run_id = ? AND file IS NOT NULL",
                [latest_run_id],
            ).fetchone()[0]
        else:
            latest_total = conn.execute(
                "SELECT COUNT(*) FROM test_results WHERE run_id = ?", [latest_run_id]
            ).fetchone()[0]
        result.update(
            latest_run_id=latest_run_id,
            latest_ok=None if latest_ok is None else bool(latest_ok),
            latest_rows=int(latest_rows),
            latest_nodeids_with_coverage=int(latest_nodeids),
            latest_nodeids_total=int(latest_total),
            latest_runner=latest_runner,
        )
    return result


def ingest_all_pending() -> list[str]:
    """Ingest every changed or not-yet-ingested run dir under ``run_root()``.

    A sidecar index (``visibility.duckdb.ingest-index.json`` beside the
    lake) remembers each run's stat fingerprint (per-file size + mtime) and
    the span-sync watermark, so unchanged runs are never re-folded and a
    no-op call is a stat sweep, not a re-read.
    Best-effort per run: one bad run never blocks the rest.
    """
    root = run_root()
    if not root.is_dir():
        return []
    if os.environ.get("TDT_VISIBILITY_HOME"):
        sibling_runs = root / "runs"
        has_candidates = any(path.is_dir() and _has_run_sources(path) for path in root.iterdir())
        if (
            not has_candidates
            and sibling_runs.is_dir()
            and any(path.is_dir() for path in sibling_runs.iterdir())
        ):
            print(
                f"observer warning: no run dirs under TDT_VISIBILITY_HOME={root}; "
                f"runs found under {sibling_runs} - set TDT_VISIBILITY_HOME to {sibling_runs}",
                file=sys.stderr,
            )
            return []
    conn = connect()
    ingested: list[str] = []
    try:
        existing = {found[0] for found in conn.execute("SELECT run_id FROM runs").fetchall()}
        index = _load_ingest_index()
        index_changed = False
        candidates = sorted(
            path for path in root.iterdir() if path.is_dir() and not path.is_symlink()
        )
        for run_dir in candidates:
            if not _has_run_sources(run_dir):
                continue
            peeked = _peek_run_id(run_dir)
            digest = _fingerprint_run(run_dir)
            if peeked in existing and index.get(peeked) == digest:
                continue
            try:
                run_id = _ingest_conn(conn, run_dir)
            except Exception as exc:
                print(
                    f"visibility: ingest failed for {run_dir.name}: {type(exc).__name__}: {exc}",
                    file=sys.stderr,
                )
                continue
            if run_id:
                ingested.append(run_id)
                existing.add(run_id)
                # Nightly coverage rides along best-effort on the same
                # connection: a coverage failure never blocks normal ingest.
                try:
                    _coverage_ingest(conn, run_dir, run_id)
                except Exception as exc:
                    print(
                        f"visibility: coverage ingest failed for {run_dir.name}: "
                        f"{type(exc).__name__}: {exc}",
                        file=sys.stderr,
                    )
                if index.get(run_id) != digest:
                    index[run_id] = digest
                    index_changed = True
        if index_changed:
            _save_ingest_index(index)
    finally:
        conn.close()
    return ingested


# --------------------------------------------------------------------------
# Spans and pruning
# --------------------------------------------------------------------------


def _performance_dir(performance_dir: Path | None) -> Path:
    if performance_dir is not None:
        return Path(performance_dir)
    for name in ("TDT_PERFORMANCE_DIR", "PERFORMANCE_DIR"):
        value = os.environ.get(name)
        if value:
            return Path(value)
    return REPO_ROOT / "harness-local" / "performance"


def _copy_span_table(
    conn: Any, table: str, columns: tuple[str, ...], watermark: int
) -> tuple[int, int]:
    """Copy one attached span table into the lake; ``(rows copied, max seen ms)``.

    A source file that lacks the table (an older recorder, a lake file copied
    by hand) is not an error: it yields nothing. Columns are projected by name
    so an additive source column never shifts a value into the wrong one, and
    the primary key makes the watermark boundary re-read a no-op.
    """
    try:
        cursor = conn.execute(f"SELECT * FROM sync_src.{table} LIMIT 0")  # noqa: S608
        found = {description[0] for description in cursor.description or []}
    except Exception:
        return 0, 0
    if not set(columns) <= found:
        return 0, 0
    projected = ", ".join(columns)
    before = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]  # noqa: S608
    target = f"INSERT INTO {table} ({projected}) SELECT {projected} FROM sync_src.{table}"  # noqa: S608
    if watermark > 0:
        conn.execute(target + " WHERE ended_unix_ms >= ? ON CONFLICT DO NOTHING", [watermark])
    else:
        conn.execute(target + " ON CONFLICT DO NOTHING")
    copied = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] - before  # noqa: S608
    file_max = conn.execute(
        f"SELECT COALESCE(MAX(ended_unix_ms), 0) FROM sync_src.{table}"  # noqa: S608
    ).fetchone()[0]
    return copied, int(file_max or 0)


def sync_spans(conn: Any, performance_dir: Path | None = None) -> int:
    """Copy telemetry spans into the lake set-wise; returns rows newly copied.

    Each ``*.duckdb`` segment is ATTACHed read-only and copied with one
    ``INSERT ... SELECT ... ON CONFLICT DO NOTHING`` per span table (job
    stages and product requests) against that table's primary key, filtered by
    the ingest-index watermark (spans at/after the highest ``ended_unix_ms``
    already seen; the boundary re-read dedupes via the PK, so same-millisecond
    late rows still land). A locked or foreign file is skipped silently.
    """
    directory = _performance_dir(performance_dir)
    if not directory.is_dir():
        return 0
    lake = lake_path().resolve()
    copied = 0
    index = _load_ingest_index()
    watermarks: dict[str, int] = {}
    max_seen: dict[str, int] = {}
    for table, (_columns, key) in _SPAN_TABLES.items():
        seen = index.get(key)
        watermarks[table] = seen if isinstance(seen, int) else 0
        max_seen[table] = watermarks[table]
    for path in sorted(directory.glob("*.duckdb")):
        if path.is_symlink() or path.resolve() == lake:
            continue
        attached = False
        try:
            conn.execute("ATTACH ? AS sync_src (READ_ONLY)", [str(path)])
            attached = True
            for table, (columns, _key) in _SPAN_TABLES.items():
                rows, file_max = _copy_span_table(conn, table, columns, watermarks[table])
                copied += rows
                max_seen[table] = max(max_seen[table], file_max)
        except Exception:
            continue
        finally:
            if attached:
                with suppress(Exception):
                    conn.execute("DETACH sync_src")
    changed = False
    for table, (_columns, key) in _SPAN_TABLES.items():
        if max_seen[table] > watermarks[table]:
            index[key] = max_seen[table]
            changed = True
    if changed:
        _save_ingest_index(index)
    route_map.refresh_if_observed(conn)
    return copied


def prune_lake(conn: Any, keep_runs: int = 200, max_age_days: int = 90) -> int:
    """Delete old runs (with their rows) and old spans; returns runs pruned.

    Runs beyond the newest ``keep_runs`` by ``started_at``, or older than
    ``max_age_days``, are removed together with their test_results/env/git
    rows (signatures are refreshed, disappearing when orphaned). Spans older
    than ``max_age_days`` go too, job spans and product request spans alike.
    Pruning never leaves zero runs when any exist: the newest run is always
    kept.
    """
    found = conn.execute("SELECT run_id, started_at FROM runs").fetchall()
    ordered = sorted(found, key=lambda item: (item[1] is not None, item[1], item[0]), reverse=True)
    keep = max(0, int(keep_runs))
    candidates = {run_id for run_id, _started in ordered[keep:]}
    now = datetime.now(UTC).replace(tzinfo=None)
    cutoff = now - timedelta(days=max_age_days)
    for run_id, started_at in ordered:
        parsed = _parse_ts(started_at)
        if parsed is not None and parsed < cutoff:
            candidates.add(run_id)
    if ordered and len(candidates) >= len(ordered):
        candidates.discard(ordered[0][0])

    epoch = datetime(1970, 1, 1)
    cutoff_ms = int((cutoff - epoch).total_seconds() * 1000)
    affected_signatures: list[str] = []
    conn.execute("BEGIN TRANSACTION")
    try:
        if candidates:
            affected_signatures = [
                row[0]
                for row in conn.execute(
                    "SELECT DISTINCT signature FROM test_results WHERE signature IS NOT NULL"
                ).fetchall()
            ]
            for delete in _RUN_DELETE_IN_SQL.values():
                conn.execute(delete, [sorted(candidates)])
        conn.execute("DELETE FROM spans WHERE ended_unix_ms < ?", [cutoff_ms])
        conn.execute("DELETE FROM product_spans WHERE ended_unix_ms < ?", [cutoff_ms])
        _refresh_signatures(conn, affected_signatures)
        conn.execute("COMMIT")
    except Exception:
        with suppress(Exception):
            conn.execute("ROLLBACK")
        raise

    with suppress(Exception):
        conn.execute("CHECKPOINT")
    if candidates:
        index = _load_ingest_index()
        for run_id in candidates:
            index.pop(run_id, None)
        _save_ingest_index(index)
    return len(candidates)
