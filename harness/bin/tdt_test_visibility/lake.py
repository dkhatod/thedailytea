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

from .common import TOOL_DIR, run_root, write_json
from .coverage_collect import discover_data_files, ingest_coverage_data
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
    "ingest_coverage",
    "ingest_run",
    "lake_path",
    "merge_lake_file",
    "normalize_failure",
    "prune_lake",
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
    " setup_ms BIGINT, call_ms BIGINT, teardown_ms BIGINT, total_ms BIGINT,"
    " attempt INTEGER, skip_reason VARCHAR, name_fingerprint VARCHAR,"
    " PRIMARY KEY (run_id, nodeid))",
    # Additive migration: pre-skip_reason lakes gain the column in place
    # (rows keep NULL, which the census coalesces back to reason_code).
    "ALTER TABLE test_results ADD COLUMN IF NOT EXISTS skip_reason VARCHAR",
    # Additive migration: the durable per-test identity for runners whose
    # nodeid embeds volatile location (vitest unit_key); NULL on old rows.
    "ALTER TABLE test_results ADD COLUMN IF NOT EXISTS name_fingerprint VARCHAR",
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
    "CREATE TABLE IF NOT EXISTS friction_filed (signature VARCHAR PRIMARY KEY,"
    " filed_at TIMESTAMP, note VARCHAR)",
    "CREATE INDEX IF NOT EXISTS runs_started_at_idx ON runs (started_at)",
    # Nightly per-test coverage (TDT_COVERAGE_NIGHTLY): one row per
    # (run, nodeid, source file); line_ranges is the flattened
    # [start, end, ...] compression of the executed line numbers and sha
    # is the source file's content digest at ingest (NULL when the file
    # no longer exists). coverage_runs is the completeness marker: a row
    # exists only when worker data files were discovered for the run.
    "CREATE TABLE IF NOT EXISTS test_coverage (run_id VARCHAR, nodeid VARCHAR,"
    " source_file VARCHAR, line_ranges INTEGER[], sha VARCHAR,"
    " PRIMARY KEY (run_id, nodeid, source_file))",
    "CREATE INDEX IF NOT EXISTS test_coverage_run_idx ON test_coverage (run_id)",
    "CREATE INDEX IF NOT EXISTS test_coverage_source_idx ON test_coverage (source_file)",
    "CREATE TABLE IF NOT EXISTS coverage_runs (run_id VARCHAR PRIMARY KEY,"
    " ok BOOLEAN, collected_at TIMESTAMP)",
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
)


_SOURCE_FILES = (
    "events.jsonl",
    "manifest.json",
    "summary.json",
    "snapshot.json",
    # Vitest failure excerpts are re-read from the native JSON at ingest,
    # so a late-arriving report must re-open an otherwise unchanged run.
    "native/vitest.json",
)
_SPAN_COLUMNS = ("job_id", "stage", "duration_ms", "outcome", "source_id", "ended_unix_ms")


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
                hasher.update(f"\0coverage/{path.name}:{stat.st_size}:{stat.st_mtime_ns}\0".encode())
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
            f"visibility: coverage ingest failed for {run_dir.name}: "
            f"{type(exc).__name__}: {exc}",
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
        return ingest_coverage_data(
            conn, run_dir, run_id, repo_root=root, module=coverage_module
        )
    own = connect()
    try:
        return ingest_coverage_data(
            own, run_dir, run_id, repo_root=root, module=coverage_module
        )
    finally:
        own.close()


def coverage_completeness(conn: Any) -> dict[str, Any]:
    """Coverage totals plus the latest collected run's nodeid coverage.

    ``latest_nodeids_total`` counts that run's ``test_results`` rows, so
    callers can see what share of the run has at least one source row.
    """
    attempted, ok_runs = conn.execute(
        "SELECT COUNT(*), COUNT(*) FILTER (ok) FROM coverage_runs"
    ).fetchone()
    total_rows, total_nodeids = conn.execute(
        "SELECT COUNT(*), COUNT(DISTINCT nodeid) FROM test_coverage"
    ).fetchone()
    latest = conn.execute(
        "SELECT run_id, ok FROM coverage_runs "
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
    }
    if latest is not None:
        latest_run_id, latest_ok = latest
        latest_rows, latest_nodeids = conn.execute(
            "SELECT COUNT(*), COUNT(DISTINCT nodeid) FROM test_coverage "
            "WHERE run_id = ?",
            [latest_run_id],
        ).fetchone()
        latest_total = conn.execute(
            "SELECT COUNT(*) FROM test_results WHERE run_id = ?", [latest_run_id]
        ).fetchone()[0]
        result.update(
            latest_run_id=latest_run_id,
            latest_ok=None if latest_ok is None else bool(latest_ok),
            latest_rows=int(latest_rows),
            latest_nodeids_with_coverage=int(latest_nodeids),
            latest_nodeids_total=int(latest_total),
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
# Lake federation: merge another lake file into this one
# --------------------------------------------------------------------------

# Tables that travel between lakes, with their primary keys (mirrors the
# SCHEMA above). Deliberately EXCLUDED, per manager decision: friction_filed
# and selection_runs are operator-local state (a friction note or shadow
# selection record describes this checkout's operator, not the test runs),
# so merging a lake must never import them.
_MERGE_TABLES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("runs", ("run_id",)),
    ("test_results", ("run_id", "nodeid")),
    ("signatures", ("signature",)),
    ("env_snapshots", ("run_id",)),
    ("git_snapshots", ("run_id",)),
    ("spans", ("job_id", "stage", "ended_unix_ms")),
    ("test_coverage", ("run_id", "nodeid", "source_file")),
    ("coverage_runs", ("run_id",)),
)
# Tables whose PK collisions are probed for differing payload before insert.
_CONFLICT_TABLES = ("runs", "test_results")
_MERGE_ALIAS = "merge_src"


def _quoted(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _row_count(conn: Any, table: str) -> int:
    row = conn.execute(f"SELECT COUNT(*) FROM main.{_quoted(table)}").fetchone()  # noqa: S608 - fixed table list, quoted
    return int(row[0]) if row else 0


def _table_columns(conn: Any, qualified: str) -> list[str] | None:
    """Column names of a table, or None when the table does not exist."""
    try:
        cursor = conn.execute(f"SELECT * FROM {qualified} LIMIT 0")  # noqa: S608 - internal qualified name, no values
    except Exception:
        return None
    return [found[0] for found in cursor.description or []]


def _conflict_count(
    conn: Any, table: str, pk: tuple[str, ...], columns: list[str]
) -> int:
    """PK collisions whose intersected payload differs (full-row compare)."""
    if not set(pk) <= set(columns):
        return 0
    compare = [column for column in columns if column not in pk]
    if not compare:
        return 0
    join = " AND ".join(f"tgt.{_quoted(key)} = src.{_quoted(key)}" for key in pk)
    differs = " OR ".join(
        f"tgt.{_quoted(column)} IS DISTINCT FROM src.{_quoted(column)}"
        for column in compare
    )
    row = conn.execute(
        f"SELECT COUNT(*) FROM main.{_quoted(table)} AS tgt"  # noqa: S608 - quoted identifiers from _MERGE_TABLES, no values
        f" JOIN {_MERGE_ALIAS}.{_quoted(table)} AS src ON {join}"
        f" WHERE {differs}"
    ).fetchone()
    return int(row[0]) if row else 0


def merge_lake_file(source_path: str | Path, conn: Any = None) -> dict[str, Any]:
    """Merge another visibility lake file into this lake, first writer wins.

    The target is ensure_schema-upgraded first (a writable ``connect()``
    when ``conn`` is not given; a caller's connection is left open). The
    source is ATTACHed READ_ONLY and every federated table (``_MERGE_TABLES``)
    is copied in ONE transaction by named-column intersection with
    ``INSERT OR IGNORE`` semantics, so an older source missing newer
    columns (or whole tables) merges what exists and NULLs the rest.
    ``friction_filed``/``selection_runs`` are operator-local, never imported.

    Before inserting, PK collisions with differing payload are probed on
    ``runs`` and ``test_results`` (full-row compare over intersected
    columns, covering outcome/signature/total_ms); collisions are counted,
    never raised, and the target row always wins. After the inserts every
    signature is value-reconciled via ``_refresh_signatures`` (counts/
    first/last recomputed, orphans deleted) inside the same transaction.

    Returns ``{table: added_count, ..., "conflicts": {table: n}}`` with
    added_count the net row delta (signatures measured after refresh).
    """
    source = Path(source_path)
    if not source.is_file():
        raise FileNotFoundError(f"lake file not found: {source}")
    if conn is None and source.resolve() == lake_path().resolve():
        # Merging the target lake into itself is the identity; ATTACHing
        # the open file would only raise a DuckDB handle conflict.
        return {
            **dict.fromkeys((table for table, _pk in _MERGE_TABLES), 0),
            "conflicts": dict.fromkeys(_CONFLICT_TABLES, 0),
        }
    own_conn = conn is None
    conn = connect() if own_conn else conn
    attached = False
    try:
        ensure_schema(conn)
        conn.execute(f"ATTACH ? AS {_MERGE_ALIAS} (READ_ONLY)", [str(source)])
        attached = True
        # Plan first (target-ordered column intersection per table), probe
        # conflicts before any insert, then copy everything atomically.
        plan: list[tuple[str, tuple[str, ...], list[str]]] = []
        conflicts: dict[str, int] = {}
        for table, pk in _MERGE_TABLES:
            target_columns = _table_columns(conn, f"main.{_quoted(table)}") or []
            source_columns = _table_columns(conn, f"{_MERGE_ALIAS}.{_quoted(table)}")
            columns = (
                []
                if source_columns is None
                else [c for c in target_columns if c in source_columns]
            )
            plan.append((table, pk, columns))
            if table in _CONFLICT_TABLES and columns:
                conflicts[table] = _conflict_count(conn, table, pk, columns)
        conflicts = {t: conflicts.get(t, 0) for t in _CONFLICT_TABLES}
        before = {table: _row_count(conn, table) for table, _pk in _MERGE_TABLES}
        conn.execute("BEGIN TRANSACTION")
        try:
            for table, _pk, columns in plan:
                if not columns:
                    continue
                column_sql = ", ".join(_quoted(column) for column in columns)
                conn.execute(
                    f"INSERT INTO main.{_quoted(table)} ({column_sql})"  # noqa: S608 - quoted identifiers from _MERGE_TABLES, no values
                    f" SELECT {column_sql} FROM {_MERGE_ALIAS}.{_quoted(table)}"
                    " ON CONFLICT DO NOTHING"
                )
            all_signatures = [
                row[0]
                for row in conn.execute(
                    "SELECT signature FROM signatures"
                    " UNION SELECT signature FROM test_results"
                    " WHERE signature IS NOT NULL"
                ).fetchall()
            ]
            _refresh_signatures(conn, all_signatures)
            conn.execute("COMMIT")
        except Exception:
            with suppress(Exception):
                conn.execute("ROLLBACK")
            raise
        result: dict[str, Any] = {
            table: _row_count(conn, table) - before[table] for table, _pk in _MERGE_TABLES
        }
        result["conflicts"] = conflicts
        return result
    finally:
        if attached:
            with suppress(Exception):
                conn.execute(f"DETACH {_MERGE_ALIAS}")
        if own_conn:
            conn.close()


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


def sync_spans(conn: Any, performance_dir: Path | None = None) -> int:
    """Copy telemetry spans into the lake set-wise; returns rows newly copied.

    Each ``*.duckdb`` segment is ATTACHed read-only and copied with one
    ``INSERT ... SELECT ... ON CONFLICT DO NOTHING`` against the spans
    primary key, filtered by the ingest-index watermark (spans at/after the
    highest ``ended_unix_ms`` already seen; the boundary re-read dedupes via
    the PK, so same-millisecond late rows still land). A locked or foreign
    file is skipped silently.
    """
    directory = _performance_dir(performance_dir)
    if not directory.is_dir():
        return 0
    lake = lake_path().resolve()
    copied = 0
    index = _load_ingest_index()
    watermark = index.get("_spans_max_ended_unix_ms")
    watermark = watermark if isinstance(watermark, int) else 0
    max_seen = watermark
    for path in sorted(directory.glob("*.duckdb")):
        if path.is_symlink() or path.resolve() == lake:
            continue
        attached = False
        try:
            conn.execute("ATTACH ? AS sync_src (READ_ONLY)", [str(path)])
            attached = True
            cursor = conn.execute("SELECT * FROM sync_src.spans LIMIT 0")
            columns = {found[0] for found in cursor.description or []}
            if not set(_SPAN_COLUMNS) <= columns:
                continue
            before = conn.execute("SELECT COUNT(*) FROM spans").fetchone()[0]
            if watermark > 0:
                conn.execute(
                    "INSERT INTO spans SELECT job_id, stage, duration_ms, outcome, "
                    "source_id, ended_unix_ms FROM sync_src.spans "
                    "WHERE ended_unix_ms >= ? ON CONFLICT DO NOTHING",
                    [watermark],
                )
            else:
                conn.execute(
                    "INSERT INTO spans SELECT job_id, stage, duration_ms, outcome, "
                    "source_id, ended_unix_ms FROM sync_src.spans ON CONFLICT DO NOTHING"
                )
            copied += conn.execute("SELECT COUNT(*) FROM spans").fetchone()[0] - before
            file_max = conn.execute(
                "SELECT COALESCE(MAX(ended_unix_ms), 0) FROM sync_src.spans"
            ).fetchone()[0]
            if file_max:
                max_seen = max(max_seen, int(file_max))
        except Exception:
            continue
        finally:
            if attached:
                with suppress(Exception):
                    conn.execute("DETACH sync_src")
    if max_seen > watermark:
        index["_spans_max_ended_unix_ms"] = max_seen
        _save_ingest_index(index)
    return copied


def prune_lake(conn: Any, keep_runs: int = 200, max_age_days: int = 90) -> int:
    """Delete old runs (with their rows) and old spans; returns runs pruned.

    Runs beyond the newest ``keep_runs`` by ``started_at``, or older than
    ``max_age_days``, are removed together with their test_results/env/git
    rows (signatures are refreshed, disappearing when orphaned). Spans older
    than ``max_age_days`` go too. Pruning never leaves zero runs when any
    exist: the newest run is always kept.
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
