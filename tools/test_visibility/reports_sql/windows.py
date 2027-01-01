"""The run-window reports: recent test runs from ``runs``, joined to ``test_results``.

Every report here picks a window from ``runs``, and the window is where the answer is
decided: a receipt row (``lake_receipts.STAGE = 'receipt'``) is one guarded command with
**no** per-test rows, so a window that lets one in picks it as the newest run and answers
``0 rows matched`` (16 Dec 2026: 1 393 receipts against 28 real runs — ``slow``,
``regressions``, ``flakes``, ``near-timeout``, ``file-budget``, ``skip-census``,
``env-attributed`` and ``parameter-flips`` all read empty over 143 612 result rows). The
exclusion is one predicate, ``_shared.TEST_RUNS``, applied in every window CTE here and in
``attribution.py`` (MTTC's run ordering and count) and ``routes.py`` (route-risk's newest
runs); ``tools/test_visibility/tests/test_visibility_report_windows.py`` fails if a copy appears
or a
window misses it. ``lake.prune_lake`` applies the same exclusion for retention.

Windows ("last 20 runs") order runs by ``started_at``, ties by ``run_id``; the lake stores
ISO-8601 UTC text or timestamps, which sort chronologically.

Heuristics worth knowing:

- ``near-timeout`` assumes the platform per-test cap is 300 s, so the default threshold
  (240 000 ms) fires at 80 % of cap and the margin to the cap is shown.
- ``mttr`` measures days until the first later *test* run carrying no test with the
  signature: a resolved *proxy*, not a verified fix. A receipt runs nothing, so it can
  neither start nor close an episode.
- ``suite-wall`` is the wall the suite took: ``finished_at - started_at`` per test-bearing
  run against a 600 s constant budget, with the result count beside it so a tiny probe run
  is visible as one. Measured on 16 Dec 2026: full verify-fast runs ran 122-161 s, one red
  took 883 s; 600 s is 4x the typical run and a quarter of the 2 400 s kill timeout.
"""

from __future__ import annotations

from ._shared import TEST_RUNS
from ._spec import ReportSpec

__all__ = ["REPORTS_WINDOWS"]

REPORTS_WINDOWS: dict[str, ReportSpec] = {
    "slow": ReportSpec(
        "Slowest tests (p95)",
        "p95 total_ms per test over the last N runs (default 20); worst first.",
        f"""
        WITH win AS (
            SELECT run_id FROM runs WHERE {TEST_RUNS}
            ORDER BY started_at DESC, run_id LIMIT $runs_window)
        SELECT tr.nodeid,
               quantile_cont(coalesce(tr.total_us / 1000.0, tr.total_ms), 0.95) AS p95_ms,
               median(coalesce(tr.total_us / 1000.0, tr.total_ms)) AS median_ms,
               max(coalesce(tr.total_us / 1000.0, tr.total_ms)) AS max_ms,
               count(*) AS samples
        FROM test_results tr JOIN win USING (run_id)
        WHERE coalesce(tr.total_us / 1000.0, tr.total_ms) IS NOT NULL
        GROUP BY tr.nodeid ORDER BY p95_ms DESC, tr.nodeid LIMIT $limit
        """,  # noqa: S608 - in-package SQL fragment, values are bound
        ("nodeid", "p95_ms", "median_ms", "max_ms", "samples"),
    ),
    "regressions": ReportSpec(
        "Regressions",
        "Latest run's median total_ms vs median of the previous 5 runs per test; "
        "flagged at >+20% and >+250 ms (needs >=2 prior runs), worst delta first.",
        f"""
        WITH win AS (
            SELECT run_id, started_at FROM runs WHERE {TEST_RUNS}
            ORDER BY started_at DESC, run_id LIMIT $runs_window),
        per_run AS (
            SELECT tr.nodeid, tr.run_id, r.started_at,
                   median(coalesce(tr.total_us / 1000.0, tr.total_ms)) AS med_ms
            FROM test_results tr JOIN runs r USING (run_id) JOIN win USING (run_id)
            WHERE coalesce(tr.total_us / 1000.0, tr.total_ms) IS NOT NULL
            GROUP BY tr.nodeid, tr.run_id, r.started_at),
        sequenced AS (
            SELECT nodeid, med_ms,
                   row_number() OVER (PARTITION BY nodeid
                                    ORDER BY started_at DESC, run_id DESC) AS seq
            FROM per_run),
        latest AS (
            SELECT run_id FROM win
            ORDER BY started_at DESC, run_id DESC LIMIT 1),
        cur AS (
            SELECT tr.nodeid,
                   median(coalesce(tr.total_us / 1000.0, tr.total_ms)) AS current_ms
            FROM test_results tr JOIN latest USING (run_id)
            WHERE coalesce(tr.total_us / 1000.0, tr.total_ms) IS NOT NULL
            GROUP BY tr.nodeid),
        prior AS (
            SELECT nodeid, median(med_ms) AS prior_ms, count(*) AS prior_runs
            FROM sequenced WHERE seq BETWEEN 2 AND 6 GROUP BY nodeid)
        SELECT c.nodeid, c.current_ms, p.prior_ms,
               (c.current_ms - p.prior_ms) AS delta_ms,
               round(100.0 * (c.current_ms - p.prior_ms) / nullif(p.prior_ms, 0), 1) AS pct_change,
               p.prior_runs
        FROM cur c JOIN prior p USING (nodeid)
        WHERE p.prior_runs >= 2 AND p.prior_ms > 0
          AND c.current_ms > p.prior_ms * 1.2 AND c.current_ms - p.prior_ms > 250
        ORDER BY delta_ms DESC, c.nodeid LIMIT $limit
        """,  # noqa: S608 - in-package SQL fragment, values are bound
        ("nodeid", "current_ms", "prior_ms", "delta_ms", "pct_change", "prior_runs"),
    ),
    "near-timeout": ReportSpec(
        "Near timeout",
        "Slowest attempt per test above threshold_ms (default 240000 ms = 80% of the "
        "assumed 300 s cap); margin to the cap is shown.",
        f"""
        WITH win AS (
            SELECT run_id FROM runs WHERE {TEST_RUNS}
            ORDER BY started_at DESC, run_id LIMIT $runs_window),
        agg AS (
            SELECT tr.nodeid, max(coalesce(tr.total_us / 1000.0, tr.total_ms)) AS max_ms,
                   count(*) AS samples
            FROM test_results tr JOIN win USING (run_id)
            WHERE coalesce(tr.total_us / 1000.0, tr.total_ms) IS NOT NULL GROUP BY tr.nodeid)
        SELECT nodeid, max_ms, (300000 - max_ms) AS margin_to_300s_cap_ms,
               round(max_ms * 100.0 / 300000, 1) AS pct_of_300s_cap, samples
        FROM agg WHERE max_ms > $threshold_ms
        ORDER BY max_ms DESC, nodeid LIMIT $limit
        """,  # noqa: S608 - in-package SQL fragment, values are bound
        ("nodeid", "max_ms", "margin_to_300s_cap_ms", "pct_of_300s_cap", "samples"),
    ),
    "file-budget": ReportSpec(
        "File time budget (latest run)",
        "Total total_ms by source file in the latest run, with share of that run's total.",
        f"""
        WITH latest AS (
            SELECT run_id FROM runs WHERE {TEST_RUNS}
            ORDER BY started_at DESC, run_id DESC LIMIT 1),
        per_file AS (
            SELECT coalesce(tr.file, '<unknown>') AS file,
                   sum(coalesce(tr.total_us / 1000.0, tr.total_ms)) AS total_ms,
                   count(*) AS tests
            FROM test_results tr JOIN latest USING (run_id)
            WHERE coalesce(tr.total_us / 1000.0, tr.total_ms) IS NOT NULL GROUP BY tr.file),
        tot AS (SELECT sum(total_ms) AS grand_total_ms FROM per_file)
        SELECT f.file, f.total_ms,
               round(100.0 * f.total_ms / nullif(t.grand_total_ms, 0), 2) AS share_pct,
               f.tests
        FROM per_file f, tot t ORDER BY f.total_ms DESC, f.file LIMIT $limit
        """,  # noqa: S608 - in-package SQL fragment, values are bound
        ("file", "total_ms", "share_pct", "tests"),
    ),
    "flakes": ReportSpec(
        "Flaky tests",
        "Tests with both passes and failures in the window: flip rate over consecutive "
        "pass/fail run outcomes ('.' passed, 'F' failed); skips counted separately.",
        f"""
        WITH win AS (
            SELECT run_id FROM runs WHERE {TEST_RUNS}
            ORDER BY started_at DESC, run_id LIMIT $runs_window),
        per_run AS (
            SELECT tr.nodeid, tr.run_id, r.started_at, arg_max(tr.outcome, tr.attempt) AS outcome
            FROM test_results tr JOIN runs r USING (run_id) JOIN win USING (run_id)
            GROUP BY tr.nodeid, tr.run_id, r.started_at),
        coded AS (
            SELECT nodeid, run_id, started_at,
                   CASE WHEN lower(outcome) IN ('passed', 'pass') THEN '.'
                        WHEN lower(outcome) IN ('failed', 'fail', 'error')
                             THEN 'F' ELSE 's' END AS code
            FROM per_run),
        pf AS (
            SELECT nodeid, started_at, code,
                   lag(code) OVER (PARTITION BY nodeid ORDER BY started_at, run_id) AS prev_code
            FROM coded WHERE code IN ('.', 'F')),
        seq AS (
            SELECT nodeid, string_agg(code, '' ORDER BY started_at, code) AS sequence,
                   count(*) FILTER (WHERE code = '.') AS passes,
                   count(*) FILTER (WHERE code = 'F') AS fails,
                   count(*) FILTER (WHERE prev_code IS NOT NULL AND prev_code <> code) AS flips,
                   count(*) AS pf_runs
            FROM pf GROUP BY nodeid),
        skips AS (
            SELECT tr.nodeid, count(*) AS skips
            FROM test_results tr JOIN win USING (run_id)
            WHERE lower(tr.outcome) IN ('skipped', 'skip', 'xfailed', 'xfail') GROUP BY tr.nodeid)
        SELECT s.nodeid, s.passes, s.fails, coalesce(k.skips, 0) AS skips,
               round(s.flips * 1.0 / nullif(s.pf_runs - 1, 0), 3) AS flip_rate, s.sequence
        FROM seq s LEFT JOIN skips k USING (nodeid)
        WHERE s.passes > 0 AND s.fails > 0
        ORDER BY flip_rate DESC, s.fails DESC, s.nodeid LIMIT $limit
        """,  # noqa: S608 - in-package SQL fragment, values are bound
        ("nodeid", "passes", "fails", "skips", "flip_rate", "sequence"),
    ),
    "skip-census": ReportSpec(
        "Skip census",
        "Skipped and xfailed results by skip_reason (falling back to reason_code"
        " for runs ingested before reason capture) per stage and host over the"
        " last N runs.",
        f"""
        WITH win AS (
            SELECT run_id FROM runs WHERE {TEST_RUNS}
            ORDER BY started_at DESC, run_id LIMIT $runs_window),
        classified AS (
            SELECT r.stage, r.host,
                   coalesce(nullif(trim(tr.skip_reason), ''), tr.reason_code)
                       AS reason_code,
                   lower(tr.outcome) IN ('xfailed', 'xfail')
                       OR lower(coalesce(tr.reason_code, '')) LIKE '%xfail%'
                       AS is_xfail,
                   lower(tr.outcome) IN ('skipped', 'skip', 'xfailed', 'xfail')
                       AS is_skip
            FROM test_results tr JOIN runs r USING (run_id)
            JOIN win USING (run_id))
        SELECT coalesce(stage, '<none>') AS stage, coalesce(host, '<none>') AS host,
               coalesce(reason_code, '<none>') AS reason_code,
               count(*) FILTER (WHERE is_skip AND NOT is_xfail) AS skips,
               count(*) FILTER (WHERE is_xfail) AS xfails,
               count(*) AS total
        FROM classified WHERE is_skip OR is_xfail
        GROUP BY coalesce(stage, '<none>'), coalesce(host, '<none>'),
                 coalesce(reason_code, '<none>')
        ORDER BY total DESC, stage, host, reason_code LIMIT $limit
        """,  # noqa: S608 - in-package SQL fragment, values are bound
        ("stage", "host", "reason_code", "skips", "xfails", "total"),
    ),
    "env-attributed": ReportSpec(
        "Failures by environment",
        "Pass/fail counts and fail rate per env bucket (corpus_present, "
        "model_files_present, pillow_version); compare the true/false buckets for lift.",
        f"""
        WITH win AS (
            SELECT run_id FROM runs WHERE {TEST_RUNS}
            ORDER BY started_at DESC, run_id LIMIT $runs_window),
        flagged AS (
            SELECT 'corpus_present' AS dimension,
                   CASE WHEN e.corpus_present IS NULL THEN '<null>'
                        WHEN e.corpus_present THEN 'true' ELSE 'false' END AS bucket,
                   lower(tr.outcome) IN ('passed', 'pass') AS is_pass,
                   lower(tr.outcome) IN ('failed', 'fail', 'error') AS is_fail
            FROM test_results tr JOIN env_snapshots e USING (run_id)
            JOIN win USING (run_id)
            UNION ALL
            SELECT 'model_files_present',
                   CASE WHEN e.model_files_present IS NULL THEN '<null>'
                        WHEN e.model_files_present THEN 'true' ELSE 'false' END,
                   lower(tr.outcome) IN ('passed', 'pass'),
                   lower(tr.outcome) IN ('failed', 'fail', 'error')
            FROM test_results tr JOIN env_snapshots e USING (run_id)
            JOIN win USING (run_id)
            UNION ALL
            SELECT 'pillow_version', coalesce(e.pillow_version, '<unknown>'),
                   lower(tr.outcome) IN ('passed', 'pass'),
                   lower(tr.outcome) IN ('failed', 'fail', 'error')
            FROM test_results tr JOIN env_snapshots e USING (run_id)
            JOIN win USING (run_id))
        SELECT dimension, bucket,
               count(*) FILTER (WHERE is_pass) AS passes,
               count(*) FILTER (WHERE is_fail) AS fails,
               round(count(*) FILTER (WHERE is_fail) * 1.0
                     / nullif(count(*) FILTER (WHERE is_pass OR is_fail), 0), 3) AS fail_rate
        FROM flagged GROUP BY dimension, bucket
        ORDER BY dimension, fail_rate DESC, bucket LIMIT $limit
        """,  # noqa: S608 - in-package SQL fragment, values are bound
        ("dimension", "bucket", "passes", "fails", "fail_rate"),
    ),
    "parameter-flips": ReportSpec(
        "Parameter flips",
        "Tests failing only in runs whose parameters JSON differs from the modal parameters JSON "
        "in the window; differing parameter keys are listed (keys added, removed or changed).",
        f"""
        WITH win AS (
            SELECT run_id FROM runs WHERE {TEST_RUNS}
            ORDER BY started_at DESC, run_id LIMIT $runs_window),
        valid AS (
            SELECT e.run_id, try_cast(e.parameters AS JSON) AS parameters_json
            FROM env_snapshots e JOIN win USING (run_id)
            WHERE e.parameters IS NOT NULL AND try_cast(e.parameters AS JSON) IS NOT NULL),
        modal AS (SELECT parameters_json FROM valid GROUP BY parameters_json
                  ORDER BY count(*) DESC, CAST(parameters_json AS VARCHAR) LIMIT 1),
        nonmodal AS (
            SELECT v.run_id, v.parameters_json FROM valid v, modal m
            WHERE v.parameters_json IS DISTINCT FROM m.parameters_json),
        fail_nonmodal AS (
            SELECT DISTINCT tr.nodeid, nm.run_id, nm.parameters_json
            FROM test_results tr JOIN nonmodal nm USING (run_id)
            WHERE lower(tr.outcome) IN ('failed', 'fail', 'error')),
        fail_modal AS (
            SELECT DISTINCT tr.nodeid
            FROM test_results tr JOIN valid v USING (run_id)
            JOIN modal m ON v.parameters_json = m.parameters_json
            WHERE lower(tr.outcome) IN ('failed', 'fail', 'error')),
        only_nonmodal AS (
            SELECT nodeid FROM fail_nonmodal EXCEPT SELECT nodeid FROM fail_modal),
        diff_keys AS (
            SELECT s.nodeid, s.k AS diff_key FROM (
                SELECT fn.nodeid, unnest(json_keys(fn.parameters_json)) AS k,
                       fn.parameters_json, m.parameters_json AS modal_json
                FROM fail_nonmodal fn, modal m) s
            WHERE json_extract_path_text(s.parameters_json, s.k)
                  IS DISTINCT FROM json_extract_path_text(s.modal_json, s.k)
            UNION
            SELECT s.nodeid, s.k FROM (
                SELECT fn.nodeid, unnest(json_keys(m.parameters_json)) AS k,
                       fn.parameters_json, m.parameters_json AS modal_json
                FROM fail_nonmodal fn, modal m) s
            WHERE json_extract_path_text(s.parameters_json, s.k)
                  IS DISTINCT FROM json_extract_path_text(s.modal_json, s.k)),
        runs_per AS (
            SELECT nodeid, count(DISTINCT run_id) AS nonmodal_fail_runs
            FROM fail_nonmodal GROUP BY nodeid),
        keys_per AS (
            SELECT nodeid, string_agg(DISTINCT diff_key, ', ' ORDER BY diff_key) AS parameter_keys
            FROM diff_keys GROUP BY nodeid)
        SELECT o.nodeid, r.nonmodal_fail_runs,
               coalesce(k.parameter_keys, '') AS differing_parameter_keys
        FROM only_nonmodal o JOIN runs_per r USING (nodeid)
        LEFT JOIN keys_per k USING (nodeid)
        ORDER BY r.nonmodal_fail_runs DESC, o.nodeid LIMIT $limit
        """,  # noqa: S608 - in-package SQL fragment, values are bound
        ("nodeid", "nonmodal_fail_runs", "differing_parameter_keys"),
    ),
    "hermeticity": ReportSpec(
        "Hermeticity trend",
        "Per recent run: plain skip count and ambient-skip count (reason_code matching "
        "%absent%/%corpus%/%model%), oldest first, with env presence flags.",
        f"""
        WITH recent AS (
            SELECT run_id, started_at, stage, host FROM (
                SELECT run_id, started_at, stage, host,
                       row_number() OVER (ORDER BY started_at DESC, run_id DESC) AS rn
                FROM runs WHERE {TEST_RUNS}) WHERE rn <= $runs_window),
        classified AS (
            SELECT tr.run_id, tr.reason_code,
                   lower(tr.outcome) IN ('skipped', 'skip', 'xfailed', 'xfail')
                       AND NOT (
                           lower(tr.outcome) IN ('xfailed', 'xfail')
                           OR lower(coalesce(tr.reason_code, '')) LIKE '%xfail%')
                       AS is_plain_skip
            FROM test_results tr JOIN recent USING (run_id))
        SELECT r.run_id, r.started_at, coalesce(r.stage, '<none>') AS stage,
               coalesce(r.host, '<none>') AS host,
               count(*) FILTER (WHERE c.is_plain_skip) AS skips,
               count(*) FILTER (WHERE c.is_plain_skip
                   AND (lower(coalesce(c.reason_code, '')) LIKE '%absent%'
                        OR lower(coalesce(c.reason_code, '')) LIKE '%corpus%'
                        OR lower(coalesce(c.reason_code, '')) LIKE '%model%'))
                   AS ambient_skips,
               e.corpus_present, e.model_files_present
        FROM recent r
        LEFT JOIN classified c USING (run_id)
        LEFT JOIN env_snapshots e USING (run_id)
        GROUP BY r.run_id, r.started_at, r.stage, r.host,
                 e.corpus_present, e.model_files_present
        ORDER BY r.started_at ASC, r.run_id LIMIT $limit
        """,  # noqa: S608 - in-package SQL fragment, values are bound
        (
            "run_id",
            "started_at",
            "stage",
            "host",
            "skips",
            "ambient_skips",
            "corpus_present",
            "model_files_present",
        ),
    ),
    "mttr": ReportSpec(
        "Time to resolved (proxy)",
        "Days from a signature's first sighting to the first later run in which no "
        "test carried it — a resolved proxy, not a verified fix. Unresolved = still "
        "carried in the latest comparable run.",
        f"""
        WITH ordered_runs AS (
            SELECT run_id, started_at,
                   row_number() OVER (ORDER BY CAST(started_at AS TIMESTAMP), run_id) AS rn
            FROM runs WHERE {TEST_RUNS}),
        sig_first AS (
            SELECT tr.signature, min(o.rn) AS first_rn
            FROM test_results tr JOIN ordered_runs o USING (run_id)
            WHERE tr.signature IS NOT NULL GROUP BY tr.signature),
        resolved AS (
            SELECT sf.signature, min(o.rn) AS resolved_rn
            FROM sig_first sf JOIN ordered_runs o ON o.rn > sf.first_rn
            WHERE NOT EXISTS (
                SELECT 1 FROM test_results tr
                WHERE tr.run_id = o.run_id AND tr.signature = sf.signature)
            GROUP BY sf.signature)
        SELECT sf.signature, fr.started_at AS first_seen_at,
               o.started_at AS resolved_at,
               CASE WHEN o.run_id IS NULL THEN 'unresolved' ELSE 'resolved' END AS status,
               CASE WHEN o.run_id IS NULL THEN NULL
                    ELSE round((epoch(CAST(o.started_at AS TIMESTAMP))
                                - epoch(CAST(fr.started_at AS TIMESTAMP))) / 86400.0, 2)
               END AS days_to_resolved_proxy,
               coalesce(s.seen_count, 0) AS seen_count
        FROM sig_first sf
        JOIN ordered_runs fr ON fr.rn = sf.first_rn
        LEFT JOIN resolved rs ON rs.signature = sf.signature
        LEFT JOIN ordered_runs o ON o.rn = rs.resolved_rn
        LEFT JOIN signatures s ON s.signature = sf.signature
        ORDER BY days_to_resolved_proxy DESC NULLS LAST, sf.signature LIMIT $limit
        """,  # noqa: S608 - in-package SQL fragment, values are bound
        (
            "signature",
            "first_seen_at",
            "resolved_at",
            "status",
            "days_to_resolved_proxy",
            "seen_count",
        ),
    ),
    "suite-wall": ReportSpec(
        "Suite wall budget (per run)",
        "Wall seconds per test-bearing run against the 600 s constant budget, with result "
        "count; newest first.",
        f"""
        WITH ranked AS (
            SELECT run_id, started_at, finished_at, stage,
                   row_number() OVER (ORDER BY started_at DESC, run_id DESC) AS seq
            FROM runs WHERE {TEST_RUNS}
              AND started_at IS NOT NULL AND finished_at IS NOT NULL),
        walled AS (
            SELECT run_id, started_at, stage,
                   round(date_diff('millisecond', started_at, finished_at) / 1000.0, 1) AS wall_s,
                   600 AS budget_s,
                   (SELECT count(*) FROM test_results tr WHERE tr.run_id = w.run_id) AS results
            FROM ranked w WHERE seq <= $runs_window)
        SELECT run_id, started_at, stage, wall_s, budget_s,
               CASE WHEN wall_s > budget_s THEN 'BREACH' ELSE 'within budget' END AS verdict,
               results
        FROM walled
        ORDER BY started_at DESC, run_id DESC LIMIT $limit
        """,  # noqa: S608 - in-package SQL fragment, values are bound
        ("run_id", "started_at", "stage", "wall_s", "budget_s", "verdict", "results"),
    ),
}
