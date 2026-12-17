"""Canned SQL reports over the DuckDB visibility lake.

Built against the frozen ``lake`` contract: ``lake.connect(read_only=...)``
returns a DuckDB connection with the schema ensured, and ``lake.lake_path()``
resolves the database file. The lake is imported lazily, at call time, so this
module imports cleanly (and every report degrades to a "no lake data yet"
markdown page) before ``lake.py`` exists or when the database is absent.
Tests may inject either a fake ``lake`` module or monkeypatch this module's
``lake_path``; both seams are honoured at call time.

All report SQL is read-only ``SELECT`` with named ``$param`` placeholders
(``$limit``, ``$runs_window``, ``$threshold_ms``) bound from a validated
params dict — values are never interpolated into SQL text. Outcome matching
is case-insensitive and accepts the pytest vocabulary (``passed`` /
``failed`` / ``skipped``, with xfail carried by ``reason_code``) plus common
aliases (``pass`` / ``fail`` / ``error`` / ``xfailed``).

Heuristics worth knowing:

- Windows ("last 20 runs") order runs by ``started_at``, ties by ``run_id``; the lake is
  to store ISO-8601 UTC text or timestamps, which sort chronologically.
- ``order-dependent`` lists co-failing tests in the same suite run as
  polluter candidates because the schema has no per-run execution sequence.
- Ambient-diff attribution (which environmental difference made a test fail
  in-suite but pass alone) needs per-test capture that the schema does not
  carry, so it is folded into ``order-dependent`` rather than invented.
- The run-window reports that pick recent test runs (``slow``, ``regressions``,
  ``flakes``, ``near-timeout``, ``file-budget``, ``skip-census``, ``env-attributed``,
  ``parameter-flips``, ``hermeticity``, ``mttr``, ``suite-wall``) live in
  ``windows.py`` beside the one receipt exclusion every window applies.
"""

from __future__ import annotations

from ._spec import ReportSpec

__all__ = ["REPORTS", "ReportSpec"]

MAX_ROWS = 200
DEFAULT_LIMIT = 50
DEFAULT_RUNS_WINDOW = 20
DEFAULT_THRESHOLD_MS = 240_000

_PARAM_NAMES = ("limit", "runs_window", "threshold_ms")


REPORTS: dict[str, ReportSpec] = {
    "compose-stages": ReportSpec(
        "Compose stages",
        "Span duration stats (median/p95) per pipeline stage plus outcome counts, all spans.",
        """
        WITH stage_stats AS (
            SELECT stage, count(*) AS n, median(duration_ms) AS median_ms,
                   quantile_cont(duration_ms, 0.95) AS p95_ms
            FROM spans GROUP BY stage),
        outcomes AS (
            SELECT stage,
                   string_agg(outcome || ':' || CAST(c AS VARCHAR), ', ' ORDER BY c DESC, outcome)
                       AS outcome_counts
            FROM (SELECT stage, coalesce(outcome, '<none>') AS outcome, count(*) AS c
                  FROM spans GROUP BY stage, coalesce(outcome, '<none>')) counts
            GROUP BY stage)
        SELECT s.stage, s.n, s.median_ms, s.p95_ms, o.outcome_counts
        FROM stage_stats s LEFT JOIN outcomes o USING (stage)
        ORDER BY s.n DESC, s.stage LIMIT $limit
        """,
        ("stage", "n", "median_ms", "p95_ms", "outcome_counts"),
    ),
    "cache-hit": ReportSpec(
        "Cache hit/miss",
        "Cache-stage spans by outcome (hit/miss effectiveness).",
        """
        SELECT stage, coalesce(outcome, '<none>') AS outcome, count(*) AS n,
               median(duration_ms) AS median_ms,
               quantile_cont(duration_ms, 0.95) AS p95_ms
        FROM spans WHERE lower(stage) LIKE '%cache%'
        GROUP BY stage, coalesce(outcome, '<none>')
        ORDER BY n DESC, stage, outcome LIMIT $limit
        """,
        ("stage", "outcome", "n", "median_ms", "p95_ms"),
    ),
    "order-dependent": ReportSpec(
        "Order-dependent tests",
        "Tests failing in suite runs but passing alone or in a single stage; co-failing tests "
        "are polluter candidates. An empty lake has no alone/single-stage run to compare.",
        """
        WITH suite_fails AS (
            SELECT DISTINCT tr.nodeid, tr.run_id
            FROM test_results tr JOIN runs r USING (run_id)
            WHERE lower(tr.outcome) IN ('failed', 'fail', 'error')
              AND lower(coalesce(r.stage, '')) NOT LIKE '%alone%'
              AND lower(coalesce(r.stage, '')) NOT LIKE '%single%'),
        alone_passes AS (
            SELECT tr.nodeid, count(DISTINCT tr.run_id) AS alone_pass_runs
            FROM test_results tr JOIN runs r USING (run_id)
            WHERE lower(tr.outcome) IN ('passed', 'pass')
              AND (lower(coalesce(r.stage, '')) LIKE '%alone%'
                   OR lower(coalesce(r.stage, '')) LIKE '%single%')
            GROUP BY tr.nodeid),
        candidates AS (
            SELECT nodeid FROM (SELECT DISTINCT nodeid FROM suite_fails) suite_nodes
            INTERSECT SELECT nodeid FROM alone_passes),
        cofail AS (
            SELECT sf.nodeid, string_agg(DISTINCT o.nodeid, ', ' ORDER BY o.nodeid) AS co_failing
            FROM suite_fails sf
            JOIN test_results o ON o.run_id = sf.run_id AND o.nodeid <> sf.nodeid
            WHERE lower(o.outcome) IN ('failed', 'fail', 'error') GROUP BY sf.nodeid)
        SELECT c.nodeid, count(DISTINCT sf.run_id) AS suite_fail_runs,
               a.alone_pass_runs, coalesce(cf.co_failing, '') AS co_failing_tests
        FROM candidates c
        JOIN suite_fails sf USING (nodeid)
        JOIN alone_passes a USING (nodeid)
        LEFT JOIN cofail cf USING (nodeid)
        GROUP BY c.nodeid, a.alone_pass_runs, cf.co_failing
        ORDER BY suite_fail_runs DESC, c.nodeid LIMIT $limit
        """,
        ("nodeid", "suite_fail_runs", "alone_pass_runs", "co_failing_tests"),
    ),
    "signatures": ReportSpec(
        "Failure signatures",
        "Signatures by seen_count (desc) with the distinct tests carrying them as failures.",
        """
        SELECT s.signature, s.seen_count,
               count(DISTINCT tr.nodeid) AS failing_tests,
               coalesce(string_agg(DISTINCT tr.nodeid, ', ' ORDER BY tr.nodeid), '') AS nodeids,
               s.first_run, s.last_run
        FROM signatures s
        LEFT JOIN test_results tr ON tr.signature = s.signature
            AND lower(tr.outcome) IN ('failed', 'fail', 'error')
        GROUP BY s.signature, s.seen_count, s.first_run, s.last_run
        ORDER BY s.seen_count DESC, s.signature LIMIT $limit
        """,
        ("signature", "seen_count", "failing_tests", "nodeids", "first_run", "last_run"),
    ),
    "never-failing": ReportSpec(
        "Never-failing tests",
        "Tests present in >=10 runs with zero failures, slowest median first — "
        "prune-review candidates.",
        """
        SELECT tr.nodeid, count(DISTINCT tr.run_id) AS runs_present,
               median(coalesce(tr.total_us / 1000.0, tr.total_ms)) AS median_ms,
               max(coalesce(tr.total_us / 1000.0, tr.total_ms)) AS max_ms,
               count(*) AS samples
        FROM test_results tr GROUP BY tr.nodeid
        HAVING count(DISTINCT tr.run_id) >= 10
           AND count(*) FILTER (WHERE lower(tr.outcome) IN ('failed', 'fail', 'error')) = 0
        ORDER BY median_ms DESC NULLS LAST, tr.nodeid LIMIT $limit
        """,
        ("nodeid", "runs_present", "median_ms", "max_ms", "samples"),
    ),
    "first-seen": ReportSpec(
        "Signature first seen",
        "Signatures joined to the git snapshot (sha + subject) of their first run, newest first.",
        """
        SELECT s.signature, coalesce(g.sha, '<none>') AS sha,
               coalesce(g.subject, '<none>') AS subject,
               r.started_at AS first_seen_at, s.seen_count
        FROM signatures s
        LEFT JOIN runs r ON r.run_id = s.first_run
        LEFT JOIN git_snapshots g ON g.run_id = s.first_run
        ORDER BY r.started_at DESC NULLS LAST, s.seen_count DESC, s.signature LIMIT $limit
        """,
        ("signature", "sha", "subject", "first_seen_at", "seen_count"),
    ),
    "dup-coverage": ReportSpec(
        "Duplicate coverage",
        "Duplicate failure groups: >1 distinct nodeid failing with the same signature "
        "in one file, or sharing a normalized signature across files.",
        """
        WITH failing AS (
            SELECT tr.nodeid, tr.file, tr.signature
            FROM test_results tr
            WHERE lower(tr.outcome) IN ('failed', 'fail', 'error') AND tr.signature IS NOT NULL),
        by_file_sig AS (
            SELECT 'same file + signature' AS kind,
                   coalesce(file, '<unknown>') || ' :: ' || signature AS "group",
                   count(DISTINCT nodeid) AS distinct_nodeids,
                   count(DISTINCT file) AS distinct_files,
                   string_agg(DISTINCT nodeid, ', ' ORDER BY nodeid) AS nodeids
            FROM failing GROUP BY file, signature
            HAVING count(DISTINCT nodeid) > 1),
        by_norm AS (
            SELECT 'same normalized signature across files' AS kind,
                   coalesce(s.normalized, f.signature) AS "group",
                   count(DISTINCT f.nodeid) AS distinct_nodeids,
                   count(DISTINCT f.file) AS distinct_files,
                   string_agg(DISTINCT f.nodeid, ', ' ORDER BY f.nodeid) AS nodeids
            FROM failing f LEFT JOIN signatures s ON s.signature = f.signature
            GROUP BY coalesce(s.normalized, f.signature)
            HAVING count(DISTINCT f.file) > 1)
        SELECT kind, "group", distinct_nodeids, distinct_files, nodeids
        FROM (SELECT * FROM by_file_sig UNION ALL SELECT * FROM by_norm)
        ORDER BY distinct_nodeids DESC, kind, "group" LIMIT $limit
        """,
        ("kind", "group", "distinct_nodeids", "distinct_files", "nodeids"),
    ),
    "run-health": ReportSpec(
        "Run health",
        "Runs with an untrustworthy/unknown verdict, a missing finished_at, or an "
        "exit_code that disagrees with the recorded failure count; issues are listed.",
        """
        WITH flagged AS (
            SELECT run_id, 'verdict untrustworthy/unknown' AS issue FROM runs
            WHERE verdict IS NULL OR lower(verdict) = 'unknown'
               OR lower(verdict) LIKE '%untrust%'
            UNION ALL
            SELECT run_id, 'missing finished_at' FROM runs WHERE finished_at IS NULL
            UNION ALL
            SELECT run_id, 'exit 0 but failures recorded' FROM runs
            WHERE exit_code = 0 AND coalesce(failed, 0) > 0
            UNION ALL
            SELECT run_id, 'exit non-zero but no failures recorded' FROM runs
            WHERE exit_code IS NOT NULL AND exit_code <> 0
              AND coalesce(failed, 0) = 0 AND coalesce(passed, 0) > 0)
        SELECT r.run_id, r.started_at, coalesce(r.stage, '<none>') AS stage,
               coalesce(r.verdict, '<none>') AS verdict, r.exit_code, r.finished_at,
               r.passed, r.failed,
               string_agg(f.issue, '; ' ORDER BY f.issue) AS issues
        FROM runs r JOIN flagged f USING (run_id)
        GROUP BY r.run_id, r.started_at, r.stage, r.verdict, r.exit_code,
                 r.finished_at, r.passed, r.failed
        ORDER BY r.started_at DESC NULLS LAST, r.run_id LIMIT $limit
        """,
        (
            "run_id",
            "started_at",
            "stage",
            "verdict",
            "exit_code",
            "finished_at",
            "passed",
            "failed",
            "issues",
        ),
    ),
}
