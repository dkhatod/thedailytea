"""The lake's tables, as data: one list, three behaviours, one version.

The lake's shape used to live in three hand-mirrored places — the DDL tuple in `lake.SCHEMA`,
`federation._MERGE_TABLES`, and `lake_ingest._RUN_DELETE_SQL`/`_RUN_DELETE_IN_SQL` — each one
annotated "mirrors the SCHEMA above", plus a `SCHEMA = 1` in the package `__init__` that nothing
read and that collided by name with the DDL tuple. Nothing could see the three disagree: a table
added to one copy silently kept the other two behaviours.

So the table is the row of data now, and the three behaviours are functions over it:
:func:`statements` (what a writable connect executes), :func:`merge_tables` (what federation
copies between lakes) and :func:`delete_sql` (what `prune_lake` and a re-ingest delete with a
run). Adding a table is one entry here; no other file lists tables.

Two fields are policies, not shape, and they carry why:

- ``travels`` — copied by :func:`federation.merge_lake_file`. Six tables stay home because each
  describes *this* checkout rather than the runs in it: ``product_spans`` and ``route_owners`` name
  the app and its routes as they stand here, ``file_churn`` this git window, ``report_usage`` and
  ``selection_runs`` this operator, ``friction_filed`` the manager's inbox. ``lake_meta`` is this
  file's own version and never travels: importing a source's stamp would relabel the target.
- ``per_run`` — rows keyed by ``run_id``, so pruning a run deletes them and a second ingest of the
  same run replaces them instead of doubling them.

``SCHEMA_VERSION`` is the layout contract behind all of it. A lake written by a
*newer* tool is
refused by the merge (:class:`LakeVersionError`), because named-column intersection would silently
drop the columns only that tool knows. An older lake has no ``lake_meta`` row at all and still
merges: merging an older lake is what federation is for.
"""

from __future__ import annotations

from typing import NamedTuple

#: Bumped when the layout changes in a way an older reader would silently mishandle.
#: 2 adds `lake_meta` (the version row itself) to the 1 schema every earlier lake carries.
#: `run_blobs` (ADR-0192) stays additive without a bump: an older *reader* merges by named-column
#: intersection, so it drops the table and reads those runs as "content not recorded" -- the
#: same honest `unknown` this file's own readers show for rows that predate it. Nothing is
#: silently wrong.
SCHEMA_VERSION = 2


class LakeVersionError(RuntimeError):
    """A source lake was written by a tool newer than this one; the merge refuses."""


class Table(NamedTuple):
    """One lake table: its DDL, its key, and the two behaviours that follow from policy."""

    name: str
    ddl: str
    pk: tuple[str, ...] = ()
    travels: bool = False
    per_run: bool = False


#: Every table, in creation order. A table is created here before anything references it, so the
#: order is load-bearing only for readers: migrations and indexes run after this list.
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
    # One row per `receipts.jsonl` an ingest has read: the file's own identity, how many rows it
    # yielded, and how many lines it could not parse. The third number is the reason the table
    # exists -- a skipped line leaves every denominator silently, and the raw reader
    # (`scripts/adoption.py`) can count it while the lake, which only saw the good rows, cannot.
    # An index of what was read, not a second copy of what was read.
    Table(
        "receipt_sources",
        "CREATE TABLE IF NOT EXISTS receipt_sources (path VARCHAR PRIMARY KEY, bytes BIGINT,"
        " sha256 VARCHAR, rows BIGINT, unparsed BIGINT,"
        " first_ts VARCHAR, last_ts VARCHAR, ingested_at TIMESTAMP)",
        pk=("path",),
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
        " corpus_present BOOLEAN, model_files_present BOOLEAN, knobs VARCHAR, extra VARCHAR)",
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
    # What a run measured, when its sha cannot say: one row per path whose content in the
    # worktree differed from HEAD at run start, holding git's own blob id for it (NULL when the
    # path was deleted). A run with no rows and `git_snapshots.dirty = false` measured the commit;
    # a dirty run with no rows predates this table, so it proves nothing (ADR-0192: evidence joins
    # by content, and an absence is `unknown`, never a guess).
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
    # Product runtime spans: one row per HTTP request, written by the API when
    # TDT_PERFORMANCE_DIR is set (the worker's job spans share this lake but
    # have no route or status). `route` is the template, never a raw path, so a
    # group-by answers "which route" instead of "which request".
    Table(
        "product_spans",
        "CREATE TABLE IF NOT EXISTS product_spans (span_id VARCHAR, method VARCHAR,"
        " route VARCHAR, status INTEGER, duration_ms DOUBLE, query_count BIGINT,"
        " rows_returned BIGINT, response_bytes BIGINT, ended_unix_ms BIGINT,"
        " PRIMARY KEY (span_id, ended_unix_ms))",
        pk=("span_id", "ended_unix_ms"),
    ),
    # Route ownership: the path template -> handler module key that joins the
    # product's spans to the coverage tables. Derived from the FastAPI app at
    # ingest (route_map.py) and replaced wholesale, so reports stay pure SQL and
    # `observe sql` can reproduce the join by hand.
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
    # Churn: one row per path in the window, refreshed by `ingest_churn`
    # (delete-then-insert; a materialised view, so history is not this
    # table's job). last_sha/last_at name the newest commit touching the
    # path, which is the second question a reader asks after a high count.
    # The report multiplies it with coverage; `ingest_churn` is the only
    # writer.
    Table(
        "file_churn",
        "CREATE TABLE IF NOT EXISTS file_churn (source_file VARCHAR PRIMARY KEY,"
        " commits BIGINT, last_sha VARCHAR, last_at TIMESTAMP)",
        pk=("source_file",),
    ),
    # Triage, as a fact rather than a memory: "this red is pre-existing" is written down once
    # per (run, file), INSERT-only, so `test_results` stays append-only. The operator's answer,
    # not the machine's -- which is why it is excluded from lake federation (`_MERGE_TABLES`):
    # whether a red is ours says nothing about another clone's. Read by `mttc`.
    Table(
        "red_attributions",
        "CREATE TABLE IF NOT EXISTS red_attributions (run_id VARCHAR, file VARCHAR,"
        " code VARCHAR, noted_at TIMESTAMP, PRIMARY KEY (run_id, file))",
        pk=("run_id", "file"),
        travels=False,  # operator-local triage; another clone's answer says nothing about ours
    ),
    # Shadow-mode selection log (phase 4 step 2): one row per recorded
    # `observe affected --record`. reasons[i] is the ';'-joined reason list
    # for selected_nodeids[i] (parallel arrays keep the row flat).
    # escaped_* stay NULL until compute_escapes scores later runs.
    Table(
        "selection_runs",
        "CREATE TABLE IF NOT EXISTS selection_runs (run_id VARCHAR, pr VARCHAR,"
        " base_sha VARCHAR, head_sha VARCHAR, selected_nodeids VARCHAR[],"
        " reasons VARCHAR[], changed_files VARCHAR[], mode VARCHAR,"
        " escaped_nodeids VARCHAR[], escaped_signatures VARCHAR[],"
        " created_at TIMESTAMP, PRIMARY KEY (run_id, pr))",
        pk=("run_id", "pr"),
    ),
    # Report/route usage telemetry: one append row per executed report,
    # sql, affected or agent-loop route (recorded best-effort by cli;
    # names only, never the sql text or params). Interrogate with
    # `observe sql "SELECT surface, name, COUNT(*) AS n FROM report_usage
    # GROUP BY surface, name ORDER BY n DESC"` before pruning a surface.
    Table(
        "report_usage",
        "CREATE TABLE IF NOT EXISTS report_usage (invoked_at TIMESTAMP, surface VARCHAR,"
        " name VARCHAR, via VARCHAR)",
    ),
    # The version row itself: `schema_version` is read by a merge to refuse a lake
    # this tool cannot read. `key`/`value` because a later fact about this file
    # (a source checkout, a rebuild date) belongs beside the version, not in a
    # second one-column table.
    Table(
        "lake_meta",
        "CREATE TABLE IF NOT EXISTS lake_meta (key VARCHAR PRIMARY KEY, value VARCHAR)",
        pk=("key",),
    ),
)

#: Additive migrations: an older lake gains the column in place, and rows keep NULL (the readers
#: coalesce back to the older column). They run after :data:`TABLES`, so their targets exist.
MIGRATIONS: tuple[str, ...] = (
    "ALTER TABLE test_results ADD COLUMN IF NOT EXISTS skip_reason VARCHAR",
    # The durable per-test identity for runners whose nodeid embeds volatile location
    # (vitest unit_key); NULL on old rows.
    "ALTER TABLE test_results ADD COLUMN IF NOT EXISTS name_fingerprint VARCHAR",
    # Microsecond total (sub-ms tests truncate to 0 in total_ms); NULL on old/vitest
    # rows, reports coalesce back to total_ms.
    "ALTER TABLE test_results ADD COLUMN IF NOT EXISTS total_us BIGINT",
    "ALTER TABLE test_coverage ADD COLUMN IF NOT EXISTS runner VARCHAR",
    "ALTER TABLE coverage_runs ADD COLUMN IF NOT EXISTS runner VARCHAR",
)

#: Indexes last: every table they name has been created by then.
INDEXES: tuple[str, ...] = (
    "CREATE INDEX IF NOT EXISTS product_spans_route_idx ON product_spans (route, ended_unix_ms)",
    "CREATE INDEX IF NOT EXISTS runs_started_at_idx ON runs (started_at)",
    "CREATE INDEX IF NOT EXISTS test_coverage_run_idx ON test_coverage (run_id)",
    "CREATE INDEX IF NOT EXISTS test_coverage_source_idx ON test_coverage (source_file)",
    "CREATE INDEX IF NOT EXISTS selection_runs_pr_idx ON selection_runs (pr)",
    "CREATE INDEX IF NOT EXISTS report_usage_name_idx ON report_usage (name)",
)


def statements() -> tuple[str, ...]:
    """Every DDL statement in execution order: tables, then migrations, then indexes.

    A function, not a constant, so a writable connect reads the manifest as it is *now*: that is
    what makes "add one entry to :data:`TABLES`" a complete change instead of three.
    """
    return tuple(table.ddl for table in TABLES) + MIGRATIONS + INDEXES


def merge_tables() -> tuple[tuple[str, tuple[str, ...]], ...]:
    """``(table, primary key)`` for every table a federation merge copies, in manifest order."""
    return tuple((table.name, table.pk) for table in TABLES if table.travels)


def delete_sql(placeholder: str = "IN ?") -> dict[str, str]:
    """``table -> DELETE`` for tables whose rows belong to a run.

    ``placeholder`` is the caller's parameter shape: ``"= ?"`` for one run (a re-ingest) and
    ``"IN ?"`` for a pruned list. The table set is the same fact either way, so it is stated once.
    """
    # The table name comes from TABLES above, never from data (S608 is about interpolation).
    return {
        table.name: f"DELETE FROM {table.name} WHERE run_id {placeholder}"  # noqa: S608
        for table in TABLES
        if table.per_run
    }
