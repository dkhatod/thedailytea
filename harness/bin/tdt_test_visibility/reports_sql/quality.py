"""Release quality ledger and defect density: the series, not one window.

The window reports answer "which test/route/desk is bad now". These two answer
the release question they cannot: *was the suite better at sha A or B, and
which area got worse?*

- `release-ledger` — one row per sha the lake has run, newest run first, with
  the two counts a release decision uses: `flake_rate` (nodeids with both pass
  and fail / tested nodeids) and `p95_ms`, plus `delta`, the biggest move
  against the sha the lake saw before it, carrying **both endpoints** so a
  reader can weigh what the report cannot. Three honest blanks: no earlier sha
  is blank, a predecessor where nothing moved is `flat`, and a sha whose runs
  never passed the completeness floor is absent by design.
- `defect-density` — failures grouped by the *area* of the failing test's
  file, with distinct signatures, distinct shas affected and each area's share
  of all failures, so "which area of the product breaks most" has one answer.

Both reuse the error-budget doctrine verbatim (>=1 decided result, >=80%
decided, >=25% of the largest run in the lake) so truncated or tiny probe runs
cannot manufacture a rate. Both are read-only, and an empty table means "not
measured" (no git snapshot to attribute, or no failure in the window), never a
healthy suite. The loudness weights and the completeness floor are SQL
constants, changed by a reviewed `reports_sql` edit, not knobs.
"""

from __future__ import annotations

from ._spec import ReportSpec

__all__ = ["REPORTS_QUALITY"]

REPORTS_QUALITY: dict[str, ReportSpec] = {
    "release-ledger": ReportSpec(
        "Release quality ledger by sha (was the suite better at A or B?)",
        "One row per sha the lake has run, newest run first: runs (complete ones only), "
        "passed/failed results at that sha, flake_rate = nodeids with both pass and fail / "
        "tested nodeids (%), and p95 total_ms. `delta` names the biggest move against the sha "
        "the lake saw before it (the row below) and carries both endpoints — "
        "flake_rate +1.8pp (0.0→1.8), p95_ms -60.0% (100→40) — so a reader can weigh the "
        "metrics the report cannot; `flat` means a predecessor exists and nothing moved, and a "
        "blank delta means there is no earlier sha to compare with (insufficient history, never "
        "invented). Only complete runs count (at least one decided result, >=80% decided, "
        ">=25% of the largest run in the lake — the error-budget doctrine), so a fast-only sha "
        "(one that only ever ran a fast stage or a truncated probe) is absent by design instead "
        "of compared on noise. Runs "
        "without a git snapshot are not attributable to a commit and never appear: an empty "
        "table means no run carried a snapshot (or none was complete), not that the suite is "
        "good. Loudness is 1pp of flake = 1pp of failure = 10% of p95, a SQL constant changed by "
        "a reviewed reports_sql edit, not a knob.",
        """
        WITH run_sizes AS (
            SELECT run_id, count(*) AS n,
                   count(*) FILTER (
                       WHERE lower(coalesce(outcome, '')) IN
                           ('passed', 'pass', 'failed', 'fail', 'error')
                   ) AS decided
            FROM test_results GROUP BY run_id),
        lake_max AS (SELECT coalesce(max(n), 0) AS max_n FROM run_sizes),
        complete_runs AS (
            SELECT r.run_id, r.started_at FROM runs r
            JOIN run_sizes c USING (run_id)
            CROSS JOIN lake_max m
            WHERE c.decided >= 1 AND c.decided >= 0.8 * c.n
              AND c.n >= 0.25 * m.max_n),
        attributed AS (
            SELECT g.sha, g.committed_at, g.subject, cr.run_id, cr.started_at,
                   tr.nodeid, lower(coalesce(tr.outcome, '')) AS outcome,
                   coalesce(tr.total_us / 1000.0, tr.total_ms) AS total_ms
            FROM complete_runs cr
            JOIN git_snapshots g USING (run_id)
            JOIN test_results tr USING (run_id)
            WHERE nullif(g.sha, '') IS NOT NULL),
        per_sha AS (
            SELECT sha,
                   max(committed_at) AS committed_at,
                   any_value(subject) AS subject,
                   count(DISTINCT run_id) AS runs,
                   max(started_at) AS last_started_at,
                   count(*) FILTER (WHERE outcome IN ('passed', 'pass')) AS passed,
                   count(*) FILTER (WHERE outcome IN ('failed', 'fail', 'error')) AS failed,
                   count(*) FILTER (
                       WHERE outcome IN ('passed', 'pass', 'failed', 'fail', 'error')
                   ) AS decided,
                   quantile_cont(total_ms, 0.95) AS p95_ms
            FROM attributed GROUP BY sha),
        per_nodeid AS (
            SELECT sha, nodeid,
                   bool_or(outcome IN ('passed', 'pass')) AS has_pass,
                   bool_or(outcome IN ('failed', 'fail', 'error')) AS has_fail
            FROM attributed GROUP BY sha, nodeid),
        flakes AS (
            SELECT sha, count(*) FILTER (WHERE has_pass AND has_fail) AS flaky,
                   count(*) FILTER (WHERE has_pass OR has_fail) AS tested
            FROM per_nodeid GROUP BY sha),
        ledger AS (
            SELECT s.sha, s.committed_at, s.subject, s.runs, s.passed, s.failed,
                   s.last_started_at,
                   CASE WHEN f.tested > 0
                        THEN round(100.0 * f.flaky / f.tested, 1) END AS flake_rate,
                   round(s.p95_ms, 1) AS p95_ms,
                   CASE WHEN s.decided > 0
                        THEN round(100.0 * s.failed / s.decided, 1) END AS failure_rate
            FROM per_sha s LEFT JOIN flakes f USING (sha)),
        with_prev AS (
            SELECT *,
                   lag(sha) OVER w AS prev_sha,
                   lag(flake_rate) OVER w AS prev_flake_rate,
                   lag(failure_rate) OVER w AS prev_failure_rate,
                   lag(p95_ms) OVER w AS prev_p95_ms
            FROM ledger
            WINDOW w AS (ORDER BY last_started_at ASC, sha ASC)),
        candidates AS (
            SELECT sha, 'flake_rate' AS metric,
                   round(flake_rate - prev_flake_rate, 1) AS delta,
                   prev_flake_rate AS prev_value, flake_rate AS current_value,
                   1.0 AS loudness, 1 AS priority
            FROM with_prev
            WHERE flake_rate IS NOT NULL AND prev_flake_rate IS NOT NULL
            UNION ALL
            SELECT sha, 'failure_rate', round(failure_rate - prev_failure_rate, 1),
                   prev_failure_rate, failure_rate, 1.0, 2
            FROM with_prev
            WHERE failure_rate IS NOT NULL AND prev_failure_rate IS NOT NULL
            UNION ALL
            SELECT sha, 'p95_ms',
                   round(100.0 * (p95_ms - prev_p95_ms) / prev_p95_ms, 1),
                   prev_p95_ms, p95_ms, 10.0, 3
            FROM with_prev
            WHERE p95_ms IS NOT NULL AND prev_p95_ms > 0),
        moved AS (
            SELECT sha, metric, delta, prev_value, current_value,
                   row_number() OVER (PARTITION BY sha
                                      ORDER BY abs(delta) / loudness DESC, priority) AS pick
            FROM candidates),
        biggest AS (
            SELECT sha,
                   CASE WHEN metric = 'p95_ms'
                        THEN printf('%s %+.1f%% (%s→%s)', metric, delta,
                                    regexp_replace(printf('%.1f', prev_value),
                                                   '[.]0$', ''),
                                    regexp_replace(printf('%.1f', current_value),
                                                   '[.]0$', ''))
                        ELSE printf('%s %+.1fpp (%.1f→%.1f)', metric, delta,
                                    prev_value, current_value) END AS delta
            FROM moved WHERE pick = 1 AND delta <> 0),
        final AS (
            SELECT l.*,
                   CASE WHEN l.prev_sha IS NULL THEN NULL
                        WHEN b.delta IS NOT NULL THEN b.delta
                        ELSE 'flat' END AS delta
            FROM with_prev l LEFT JOIN biggest b USING (sha))
        SELECT substring(sha, 1, 7) AS sha,
               committed_at,
               CASE WHEN length(coalesce(subject, '')) > 60
                    THEN substring(subject, 1, 59) || '…' ELSE coalesce(subject, '') END
                   AS subject,
               runs, passed, failed, flake_rate, p95_ms, delta
        FROM final
        ORDER BY last_started_at DESC, sha DESC LIMIT $limit
        """,
        (
            "sha",
            "committed_at",
            "subject",
            "runs",
            "passed",
            "failed",
            "flake_rate",
            "p95_ms",
            "delta",
        ),
    ),
    "defect-density": ReportSpec(
        "Defect density by area (which area breaks most?)",
        "Failures by area over the last N complete runs, worst first: failing results, distinct "
        "recorded signatures, distinct shas affected and each area's share of all failures in "
        "the window, so 'which area of the product breaks most' has one answer. Area comes from "
        "the failing test's file: the top-level directory under backend/tests/, harness/tests/ "
        "or scripts/tests/ (backend/tests/curated/test_x.py is 'curated'), else the file's own "
        "basename (backend/tests/test_account.py is 'test_account.py'). The window counts only "
        "complete runs (at least one decided result, >=80% decided, >=25% of the largest run in "
        "the lake), like error-budget, so a truncated probe run cannot pad an area; "
        "shas_affected is "
        "blank when no run in the window has a git snapshot (never 0, which would read as 'no "
        "commit affected'), and distinct signatures are the recorded ones only (a row without a "
        "signature undercounts causes). Empty means no failure in the window, not a healthy "
        "product.",
        """
        WITH run_sizes AS (
            SELECT run_id, count(*) AS n,
                   count(*) FILTER (
                       WHERE lower(coalesce(outcome, '')) IN
                           ('passed', 'pass', 'failed', 'fail', 'error')
                   ) AS decided
            FROM test_results GROUP BY run_id),
        lake_max AS (SELECT coalesce(max(n), 0) AS max_n FROM run_sizes),
        complete_runs AS (
            SELECT r.run_id, r.started_at FROM runs r
            JOIN run_sizes c USING (run_id)
            CROSS JOIN lake_max m
            WHERE c.decided >= 1 AND c.decided >= 0.8 * c.n
              AND c.n >= 0.25 * m.max_n),
        last_runs AS (
            SELECT run_id FROM complete_runs
            ORDER BY started_at DESC, run_id DESC LIMIT $runs_window),
        failures AS (
            SELECT tr.run_id, tr.nodeid, tr.signature,
                   coalesce(nullif(tr.file, ''), split_part(tr.nodeid, '::', 1),
                            '<unknown>') AS fpath
            FROM test_results tr JOIN last_runs USING (run_id)
            WHERE lower(coalesce(tr.outcome, '')) IN ('failed', 'fail', 'error')),
        split AS (
            SELECT run_id, nodeid, signature, fpath,
                   regexp_replace(fpath, '^(backend|harness|scripts)/tests/', '') AS under
            FROM failures),
        areas AS (
            SELECT run_id, nodeid, signature,
                   CASE
                       WHEN position('/' IN under) > 0 THEN split_part(under, '/', 1)
                       ELSE regexp_extract(under, '([^/]+)$', 1)
                   END AS area
            FROM split),
        per_area AS (
            SELECT a.area,
                   count(*) AS failing_results,
                   count(DISTINCT a.signature) AS signatures,
                   CASE WHEN count(g.sha) = 0 THEN NULL
                        ELSE count(DISTINCT g.sha) END AS shas_affected
            FROM areas a LEFT JOIN git_snapshots g USING (run_id)
            GROUP BY a.area)
        SELECT area, failing_results, signatures, shas_affected,
               round(100.0 * failing_results / sum(failing_results) OVER (), 1) AS share_pct
        FROM per_area
        ORDER BY failing_results DESC, signatures DESC, area LIMIT $limit
        """,
        ("area", "failing_results", "signatures", "shas_affected", "share_pct"),
    ),
}
