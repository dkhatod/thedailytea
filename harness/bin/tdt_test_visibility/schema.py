"""The lake's tables, as data: one list, three behaviours, one version.

The lake's shape used to live in three hand-mirrored copies — the DDL tuple in `lake.SCHEMA`,
`federation._MERGE_TABLES` and the delete SQL in `lake_ingest` — each annotated "mirrors the
SCHEMA above", plus an unread `SCHEMA = 1` in `__init__`. The table is one row of data now and the
three behaviours are functions over it: :func:`statements` (writable connect), :func:`merge_tables`
(federation) and :func:`delete_sql` (prune and re-ingest). Adding a table is one entry here; no
other file lists tables.

Two fields are policies, not shape, and they carry why:

- ``travels`` — copied by :func:`federation.merge_lake_file`. Six tables stay home because each
  describes *this* checkout, not its runs: ``product_spans`` and ``route_owners`` name the app and
  its routes here, ``file_churn`` this git window, ``report_usage`` and ``selection_runs`` this
  operator, ``friction_filed`` the inbox. ``lake_meta`` never travels: importing a source's stamp
  would relabel the target.
- ``per_run`` — rows keyed by ``run_id``, so pruning a run deletes them and a second ingest of the
  same run replaces them instead of doubling them.

``SCHEMA_VERSION`` is the layout contract behind all of it. A lake written by a *newer* tool is
refused by the merge (:class:`LakeVersionError`), because named-column intersection would silently
drop the columns only that tool knows. An older lake has no ``lake_meta`` row at all and still
merges: merging an older lake is what federation is for.
"""

from __future__ import annotations

from typing import Any, NamedTuple

from .receipt_sources import DDL as RECEIPT_SOURCES

#: Bumped when the layout changes in a way an older reader would silently mishandle.
#: 2 adds `lake_meta`; 3 renames `env_snapshots.knobs` to `parameters` (a v2 reader merging a v3
#: lake would intersect the columns to nothing and drop every env row, so it refuses instead).
#: A writable connect renames an existing v2 lake in place via :func:`apply_column_renames`; reads
#: never migrate (a read-only open still fails loudly on the old name), and deleting the gitignored
#: lake then `make visibility-ingest` rebuilds it. `run_blobs` (ADR-0192) stays additive without a
#: bump: an older *reader* merges by named-column intersection, so it drops the table and reads
#: those runs as "content not recorded" -- the same honest `unknown` this file's own readers show
#: for rows that predate it. Nothing is silently wrong.
SCHEMA_VERSION = 3


class LakeVersionError(RuntimeError):
    """A source lake was written by a tool newer than this one; the merge refuses."""


class Table(NamedTuple):
    """One lake table: its DDL, its key, and the two behaviours that follow from policy."""

    name: str
    ddl: str
    pk: tuple[str, ...] = ()
    travels: bool = False
    per_run: bool = False


#: Every table in creation order (created before referenced); migrations and indexes run last.
TABLES: tuple[Table, ...] = (
    Table(
        "runs",
        "CREATE TABLE IF NOT EXISTS runs (run_id VARCHAR PRIMARY KEY, started_at TIMESTAMP,"
        " finished_at TIMESTAMP, stage VARCHAR, exit_code INTEGER, verdict VARCHAR,"
        " passed INTEGER, failed INTEGER, skipped INTEGER, xfail INTEGER, host VARCHAR)",
        pk=("run_id",),
        travels=True,
        per_run=True,
    ),
    Table(
        "test_results",
        "CREATE TABLE IF NOT EXISTS test_results (run_id VARCHAR, nodeid VARCHAR, file VARCHAR,"
        " line INTEGER, outcome VARCHAR, reason_code VARCHAR, signature VARCHAR,"
        " setup_ms BIGINT, call_ms BIGINT, teardown_ms BIGINT, total_ms BIGINT, total_us BIGINT,"
        " attempt INTEGER, skip_reason VARCHAR, name_fingerprint VARCHAR,"
        " PRIMARY KEY (run_id, nodeid))",
        pk=("run_id", "nodeid"),
        travels=True,
        per_run=True,
    ),
    Table(
        "signatures",
        "CREATE TABLE IF NOT EXISTS signatures (signature VARCHAR PRIMARY KEY, normalized VARCHAR,"
        " sample VARCHAR, first_run VARCHAR, last_run VARCHAR, seen_count BIGINT)",
        pk=("signature",),
        travels=True,
    ),
    Table(
        "env_snapshots",
        "CREATE TABLE IF NOT EXISTS env_snapshots (run_id VARCHAR PRIMARY KEY,"
        " python_version VARCHAR, pillow_version VARCHAR, platform VARCHAR,"
        " corpus_present BOOLEAN, model_files_present BOOLEAN, parameters VARCHAR, extra VARCHAR)",
        pk=("run_id",),
        travels=True,
        per_run=True,
    ),
    Table(
        "git_snapshots",
        "CREATE TABLE IF NOT EXISTS git_snapshots (run_id VARCHAR PRIMARY KEY, sha VARCHAR,"
        " branch VARCHAR, dirty BOOLEAN, subject VARCHAR, committed_at TIMESTAMP)",
        pk=("run_id",),
        travels=True,
        per_run=True,
    ),
    # What a run measured when its sha cannot say: one row per path whose worktree content differed
    # from HEAD at run start, holding git's blob id (NULL when deleted). No rows with
    # `git_snapshots.dirty = false` measured the commit; a dirty run with none predates this table
    # and proves nothing (ADR-0192: evidence joins by content; absence is `unknown`, never a guess).
    Table(
        "run_blobs",
        "CREATE TABLE IF NOT EXISTS run_blobs (run_id VARCHAR, path VARCHAR, blob VARCHAR,"
        " PRIMARY KEY (run_id, path))",
        pk=("run_id", "path"),
        travels=True,
        per_run=True,
    ),
    Table(
        "spans",
        "CREATE TABLE IF NOT EXISTS spans (job_id VARCHAR, stage VARCHAR, duration_ms BIGINT,"
        " outcome VARCHAR, source_id VARCHAR, ended_unix_ms BIGINT,"
        " PRIMARY KEY (job_id, stage, ended_unix_ms))",
        pk=("job_id", "stage", "ended_unix_ms"),
        travels=True,
    ),
    # Product runtime spans: one HTTP request per row, written by the API when TDT_PERFORMANCE_DIR
    # is set (the worker's job spans share this lake but have no route or status). `route` is the
    # template, never a raw path, so a group-by answers "which route", not "which request".
    Table(
        "product_spans",
        "CREATE TABLE IF NOT EXISTS product_spans (span_id VARCHAR, method VARCHAR,"
        " route VARCHAR, status INTEGER, duration_ms DOUBLE, query_count BIGINT,"
        " rows_returned BIGINT, response_bytes BIGINT, ended_unix_ms BIGINT,"
        " PRIMARY KEY (span_id, ended_unix_ms))",
        pk=("span_id", "ended_unix_ms"),
    ),
    # Route ownership: the path template -> handler module key joining product spans to coverage.
    # Derived from the FastAPI app at ingest (route_map.py), replaced wholesale so reports stay
    # pure SQL and `observe sql` can reproduce the join by hand.
    Table(
        "route_owners",
        "CREATE TABLE IF NOT EXISTS route_owners (route VARCHAR, method VARCHAR,"
        " source_file VARCHAR, PRIMARY KEY (route, method))",
        pk=("route", "method"),
    ),
    Table(
        "friction_filed",
        "CREATE TABLE IF NOT EXISTS friction_filed (signature VARCHAR PRIMARY KEY,"
        " filed_at TIMESTAMP, note VARCHAR)",
        pk=("signature",),
    ),
    # Nightly per-test coverage (TDT_COVERAGE_NIGHTLY): one row per (run, nodeid, source file);
    # line_ranges is the flattened [start, end, ...] of executed lines, sha the source file's digest
    # at ingest (NULL when gone). coverage_runs is the completeness marker: a row exists only when
    # worker data files were discovered. runner distinguishes the producers: 'pytest' rows carry
    # per-test nodeids, 'vitest' rows test-file nodeids (file-level aggregate); rows written before
    # the column keep runner NULL, which readers treat as legacy 'pytest'.
    Table(
        "test_coverage",
        "CREATE TABLE IF NOT EXISTS test_coverage (run_id VARCHAR, nodeid VARCHAR,"
        " source_file VARCHAR, line_ranges INTEGER[], sha VARCHAR, runner VARCHAR,"
        " PRIMARY KEY (run_id, nodeid, source_file))",
        pk=("run_id", "nodeid", "source_file"),
        travels=True,
        per_run=True,
    ),
    Table(
        "coverage_runs",
        "CREATE TABLE IF NOT EXISTS coverage_runs (run_id VARCHAR PRIMARY KEY,"
        " ok BOOLEAN, collected_at TIMESTAMP, runner VARCHAR)",
        pk=("run_id",),
        travels=True,
        per_run=True,
    ),
    # Churn: one row per path in the window, refreshed by `ingest_churn` (delete-then-insert; a
    # materialised view, so history is not this table's job). last_sha/last_at name the newest
    # commit touching the path, the second question after a high count; the report multiplies it
    # with coverage and `ingest_churn` is the only writer.
    Table(
        "file_churn",
        "CREATE TABLE IF NOT EXISTS file_churn (source_file VARCHAR PRIMARY KEY,"
        " commits BIGINT, last_sha VARCHAR, last_at TIMESTAMP)",
        pk=("source_file",),
    ),
    # Triage as a fact: "this red is pre-existing" is written once per (run, file), INSERT-only,
    # so `test_results` stays append-only. The operator's answer, not the machine's -- excluded
    # from federation: another clone's answer says nothing about ours. Read by `mttc`.
    Table(
        "red_attributions",
        "CREATE TABLE IF NOT EXISTS red_attributions (run_id VARCHAR, file VARCHAR,"
        " code VARCHAR, noted_at TIMESTAMP, PRIMARY KEY (run_id, file))",
        pk=("run_id", "file"),
        travels=False,  # operator-local triage; another clone's answer says nothing about ours
    ),
    # Shadow-mode selection log (phase 4 step 2): one row per recorded `observe affected --record`;
    # reasons[i] is the ';'-joined reason list for selected_nodeids[i] (parallel arrays keep the row
    # flat). escaped_* stay NULL until a truth run at the selection's head_sha judges it.
    Table(
        "selection_runs",
        "CREATE TABLE IF NOT EXISTS selection_runs (run_id VARCHAR, pr VARCHAR,"
        " base_sha VARCHAR, head_sha VARCHAR, selected_nodeids VARCHAR[],"
        " reasons VARCHAR[], changed_files VARCHAR[], mode VARCHAR,"
        " escaped_nodeids VARCHAR[], escaped_signatures VARCHAR[],"
        " created_at TIMESTAMP, PRIMARY KEY (run_id, pr))",
        pk=("run_id", "pr"),
    ),
    # Report/route usage telemetry: one append row per executed report, sql, affected or agent-loop
    # route (best-effort by cli; names only, never sql text or params). Interrogate with
    # `observe sql "SELECT surface, name, COUNT(*) AS n FROM report_usage GROUP BY surface, name
    # ORDER BY n DESC"` before pruning a surface.
    Table(
        "report_usage",
        "CREATE TABLE IF NOT EXISTS report_usage (invoked_at TIMESTAMP, surface VARCHAR,"
        " name VARCHAR, via VARCHAR)",
    ),
    # The version row itself: `schema_version` is read by a merge to refuse a lake this tool cannot
    # read. `key`/`value` because a later fact about this file (a source checkout, a rebuild date)
    # belongs beside the version, not in a second one-column table.
    Table(
        "lake_meta",
        "CREATE TABLE IF NOT EXISTS lake_meta (key VARCHAR PRIMARY KEY, value VARCHAR)",
        pk=("key",),
    ),
)

#: Additive migrations: an older lake gains the column in place, old rows keep NULL (readers
#: coalesce back to the older column). They run after :data:`TABLES`, so their targets exist.
MIGRATIONS: tuple[str, ...] = (
    "ALTER TABLE test_results ADD COLUMN IF NOT EXISTS skip_reason VARCHAR",
    # Durable per-test identity for nodeids with volatile location (vitest); NULL on old rows.
    "ALTER TABLE test_results ADD COLUMN IF NOT EXISTS name_fingerprint VARCHAR",
    # Microsecond total (sub-ms truncates to 0 in total_ms); NULL reports coalesce to total_ms.
    "ALTER TABLE test_results ADD COLUMN IF NOT EXISTS total_us BIGINT",
    "ALTER TABLE test_coverage ADD COLUMN IF NOT EXISTS runner VARCHAR",
    "ALTER TABLE coverage_runs ADD COLUMN IF NOT EXISTS runner VARCHAR",
)

#: In-place column renames `(table, old, new)`. Not SQL in :data:`MIGRATIONS` because DuckDB has
#: no ``RENAME COLUMN IF EXISTS``: applied guarded against ``information_schema`` instead, and
#: read by federation so an older source's old column lands in the target's new one.
COLUMN_RENAMES: tuple[tuple[str, str, str], ...] = (("env_snapshots", "knobs", "parameters"),)


#: Indexes last: every table they name has been created by then.
INDEXES: tuple[str, ...] = (
    "CREATE INDEX IF NOT EXISTS product_spans_route_idx ON product_spans (route, ended_unix_ms)",
    "CREATE INDEX IF NOT EXISTS runs_started_at_idx ON runs (started_at)",
    "CREATE INDEX IF NOT EXISTS test_coverage_run_idx ON test_coverage (run_id)",
    "CREATE INDEX IF NOT EXISTS test_coverage_source_idx ON test_coverage (source_file)",
    "CREATE INDEX IF NOT EXISTS selection_runs_pr_idx ON selection_runs (pr)",
    "CREATE INDEX IF NOT EXISTS report_usage_name_idx ON report_usage (name)",
)


def apply_column_renames(conn: Any) -> None:
    """Rename each :data:`COLUMN_RENAMES` column present under its old name and absent new."""
    for table, old, new in COLUMN_RENAMES:
        found = {
            row[0]
            for row in conn.execute(
                "SELECT column_name FROM information_schema.columns WHERE table_name = ?", [table]
            ).fetchall()
        }
        if old in found and new not in found:
            conn.execute(f'ALTER TABLE "{table}" RENAME COLUMN "{old}" TO "{new}"')


def statements() -> tuple[str, ...]:
    """Every DDL statement in execution order: tables, then migrations, then indexes.

    A function, so a writable connect reads the manifest now: one :data:`TABLES` entry is all.
    """
    # The receipt index never federates and is not per-run, so it is not in TABLES: its DDL and its
    # writer are `receipt_sources.py`'s. It still has to exist on every lake.
    return tuple(table.ddl for table in TABLES) + MIGRATIONS + INDEXES + RECEIPT_SOURCES


def merge_tables() -> tuple[tuple[str, tuple[str, ...]], ...]:
    """``(table, primary key)`` for every table a federation merge copies, in manifest order."""
    return tuple((table.name, table.pk) for table in TABLES if table.travels)


def delete_sql(placeholder: str = "IN ?") -> dict[str, str]:
    """``table -> DELETE`` for tables whose rows belong to a run.

    ``placeholder`` is ``"= ?"`` for one run or ``"IN ?"`` for prune; the table set is one fact.
    """
    # The table name comes from TABLES above, never from data (S608 is about interpolation).
    return {
        table.name: f"DELETE FROM {table.name} WHERE run_id {placeholder}"  # noqa: S608
        for table in TABLES
        if table.per_run
    }
