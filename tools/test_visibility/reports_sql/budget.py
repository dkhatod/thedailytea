"""The two budget reports: a suite SLO burn, and the same window by desk.

Both read the same window, and that window is the point: **complete runs only**
(the shared ``_shared.COMPLETE_RUNS`` floor — at least one decided result, at
least 80% decided, at least 25% of the largest run in the lake). A truncated,
aborted or tiny probe run is a measurement artifact, and pooling one as a full
window member manufactures or masks drift. The size floor is relative, not
absolute, so a uniformly small lake still qualifies.

- ``error-budget`` — three metrics against SQL-constant budgets, so the report
  is one page a skimmer can act on: ``flake_rate`` = nodeids with both a pass
  and a fail / tested nodeids (budget 2%: more than one flaky test in 50
  exercised nodeids is chronic noise); ``failure_rate`` = failed / decided
  results, pass+fail only, unknowns excluded (budget 5%: red on more than one
  in 20 is burning); ``duration_drift`` = p95 total_ms against the prior window
  (budget +20%: the regressions lift the tail). ``BREACH`` when observed
  exceeds budget; fewer than 3 runs in the window, or no prior p95, reads
  ``insufficient history`` with no percentage, never a fake number.
  ``reports.py``'s param whitelist (limit/runs_window/threshold_ms) carries no
  budget parameter: a budget is a reviewed edit to this file, not a per-run option.
- ``desk-debt`` — the same window grouped by desk, clean desks last so zero
  debt stays visible. Desk heuristic: ``test_curated_<topic>_*.py`` is
  ``curated/<topic>``; any other ``test_<desk>_*.py`` (in any directory) is
  ``<desk>``; every other file's desk is its basename. A desk failing only in
  truncated or tiny probe runs is absent, by the same floor.

Both are read-only. An empty result and ``insufficient history`` are different
answers and both mean "not measured", never "clean".
"""

from __future__ import annotations

from ._shared import COMPLETE_RUNS
from ._spec import ReportSpec

REPORTS_BUDGET: dict[str, ReportSpec] = {
    "error-budget": ReportSpec(
        "Error budget (suite SLO burn)",
        "Suite SLO burn over the last N runs against the prior N: flake_rate, failure_rate "
        "and duration_drift, each against its SQL-constant budget. Verdict BREACH, within "
        "budget or 'insufficient history'.",
        f"""
        WITH {COMPLETE_RUNS},
        ranked AS (
            SELECT run_id,
                   row_number() OVER (ORDER BY started_at DESC, run_id DESC) rn
            FROM complete_runs),
        window_runs AS (SELECT run_id FROM ranked WHERE rn <= $runs_window),
        prior_runs AS (SELECT run_id FROM ranked WHERE rn > $runs_window AND rn <= 2*$runs_window),
        run_counts AS (
            SELECT (SELECT count(*) FROM window_runs) AS runs_in_window,
                   (SELECT count(*) FROM prior_runs) AS prior_runs),
        current_results AS (
            SELECT tr.nodeid, lower(tr.outcome) AS outcome,
                   coalesce(tr.total_us / 1000.0, tr.total_ms) AS total_ms
            FROM test_results tr JOIN window_runs USING (run_id)),
        prior_results AS (SELECT coalesce(tr.total_us / 1000.0, tr.total_ms) AS total_ms
                          FROM test_results tr JOIN prior_runs USING (run_id)),
        per_nodeid AS (
            SELECT nodeid, bool_or(outcome IN ('passed', 'pass')) AS has_pass,
                   bool_or(outcome IN ('failed', 'fail', 'error')) AS has_fail
            FROM current_results GROUP BY nodeid),
        flake_counts AS (
            SELECT count(*) FILTER (WHERE has_pass AND has_fail) AS flaky_nodeids,
                   count(*) FILTER (WHERE has_pass OR has_fail) AS tested_nodeids FROM per_nodeid),
        result_counts AS (
            SELECT count(*) FILTER (WHERE outcome IN ('failed', 'fail', 'error')) AS failed_results,
                   count(*) FILTER (
                       WHERE outcome IN ('passed', 'pass', 'failed', 'fail', 'error')
                   ) AS all_results FROM current_results),
        p95s AS (
            SELECT (SELECT quantile_cont(total_ms, 0.95) FROM current_results
                    WHERE total_ms IS NOT NULL) AS current_p95_ms,
                   (SELECT quantile_cont(total_ms, 0.95) FROM prior_results
                    WHERE total_ms IS NOT NULL) AS prior_p95_ms)
        SELECT 'flake_rate' AS metric,
               CASE WHEN rc.runs_in_window >= 3 AND fc.tested_nodeids > 0
                    THEN round(100.0 * fc.flaky_nodeids / fc.tested_nodeids, 2) END AS observed_pct,
               2 AS budget_pct,
               CASE WHEN rc.runs_in_window < 3 OR fc.tested_nodeids = 0 THEN 'insufficient history'
                    WHEN 100.0 * fc.flaky_nodeids / fc.tested_nodeids > 2.0 THEN 'BREACH'
                    ELSE 'within budget' END AS verdict,
               CAST(fc.flaky_nodeids AS VARCHAR) || ' flaky / '
                   || CAST(fc.tested_nodeids AS VARCHAR) || ' tested nodeids' AS evidence
        FROM run_counts rc, flake_counts fc
        UNION ALL
        SELECT 'failure_rate',
               CASE WHEN rc.runs_in_window >= 3 AND ct.all_results > 0
                    THEN round(100.0 * ct.failed_results / ct.all_results, 2) END,
               5,
               CASE WHEN rc.runs_in_window < 3 OR ct.all_results = 0 THEN 'insufficient history'
                    WHEN 100.0 * ct.failed_results / ct.all_results > 5.0 THEN 'BREACH'
                    ELSE 'within budget' END,
               CAST(ct.failed_results AS VARCHAR) || ' failed / '
                   || CAST(ct.all_results AS VARCHAR) || ' decided results'
        FROM run_counts rc, result_counts ct
        UNION ALL
        SELECT 'duration_drift',
               CASE WHEN rc.runs_in_window >= 3 AND rc.prior_runs >= 1 AND p.prior_p95_ms > 0
                        AND p.current_p95_ms IS NOT NULL
                    THEN round(100.0 * (p.current_p95_ms - p.prior_p95_ms) / p.prior_p95_ms, 2) END,
               20,
               CASE WHEN rc.runs_in_window < 3 OR rc.prior_runs = 0 OR p.prior_p95_ms IS NULL
                        OR p.prior_p95_ms <= 0 OR p.current_p95_ms IS NULL
                    THEN 'insufficient history'
                    WHEN 100.0 * (p.current_p95_ms - p.prior_p95_ms) / p.prior_p95_ms > 20.0
                    THEN 'BREACH' ELSE 'within budget' END,
               CASE WHEN p.prior_p95_ms IS NULL AND p.current_p95_ms IS NULL
                    THEN 'no p95 in either window'
                    WHEN p.prior_p95_ms IS NULL
                    THEN 'no prior-window p95 (prior runs: '
                         || CAST(rc.prior_runs AS VARCHAR) || ')'
                    WHEN p.current_p95_ms IS NULL
                    THEN 'no current-window p95'
                    ELSE 'p95 ' || CAST(p.current_p95_ms AS VARCHAR) || ' ms vs prior '
                         || CAST(p.prior_p95_ms AS VARCHAR) || ' ms over '
                         || CAST(rc.prior_runs AS VARCHAR) || ' prior run(s)' END
        FROM run_counts rc, p95s p
        ORDER BY CASE metric WHEN 'flake_rate' THEN 1 WHEN 'failure_rate' THEN 2 ELSE 3 END
        LIMIT $limit
        """,  # noqa: S608 - in-package SQL fragment, values are bound
        ("metric", "observed_pct", "budget_pct", "verdict", "evidence"),
    ),
    "desk-debt": ReportSpec(
        "Desk debt",
        "Debt by desk over the last N complete runs, worst first: failing results, "
        "flaky nodeids, p95 ms, skips; clean desks last. "
        "Desk = curated/<topic> or test_<desk>_*.py, else file name.",
        f"""
        WITH {COMPLETE_RUNS},
        win AS (SELECT run_id FROM complete_runs
                ORDER BY started_at DESC, run_id DESC LIMIT $runs_window),
        with_file AS (
            SELECT tr.nodeid, lower(tr.outcome) AS outcome,
                   coalesce(tr.total_us / 1000.0, tr.total_ms) AS total_ms,
                   coalesce(nullif(tr.file,''), split_part(tr.nodeid,'::',1), '<unknown>') AS fpath
            FROM test_results tr JOIN win USING (run_id)),
        classified AS (
            SELECT CASE WHEN regexp_matches(bname, '^test_curated_([^_.]+)(?:_.*)?[.]py$')
                        THEN 'curated/' || regexp_extract(bname, '^test_curated_([^_.]+)', 1)
                        WHEN regexp_matches(bname, '^test_([^_]+)_.+[.]py$')
                        THEN regexp_extract(bname, '^test_([^_]+)_', 1) ELSE bname END AS desk,
                   nodeid,
                   outcome IN ('passed', 'pass') AS is_pass,
                   outcome IN ('failed', 'fail', 'error') AS is_fail,
                   outcome IN ('skipped', 'skip', 'xfailed', 'xfail') AS is_skip,
                   total_ms
            FROM (SELECT *, coalesce(nullif(regexp_extract(fpath, '([^/]+)$', 1), ''),
                                     '<unknown>') AS bname FROM with_file)),
        per_nodeid AS (
            SELECT desk, nodeid, bool_or(is_pass) AS has_pass, bool_or(is_fail) AS has_fail
            FROM classified GROUP BY desk, nodeid),
        flaky AS (SELECT desk, count(*) AS flaky_nodeids FROM per_nodeid
                  WHERE has_pass AND has_fail GROUP BY desk)
        SELECT c.desk,
               count(*) FILTER (WHERE c.is_fail) AS failing_results,
               coalesce(f.flaky_nodeids, 0) AS flaky_nodeids,
               quantile_cont(c.total_ms, 0.95) AS p95_ms,
               count(*) FILTER (WHERE c.is_skip) AS skips, count(*) AS total_results
        FROM classified c LEFT JOIN flaky f USING (desk)
        GROUP BY c.desk, f.flaky_nodeids
        ORDER BY failing_results DESC, flaky_nodeids DESC, c.desk ASC LIMIT $limit
        """,  # noqa: S608 - in-package SQL fragment, values are bound
        ("desk", "failing_results", "flaky_nodeids", "p95_ms", "skips", "total_results"),
    ),
}
