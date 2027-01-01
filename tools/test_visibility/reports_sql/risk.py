"""Canned report: where the next hour of testing effort should go.

The lake answers three questions separately — what changed (``file_churn``),
what a run executed (``test_coverage``) and what failed (``test_results``) —
and no single one of them tells a team what to test next. Churn alone names
the busiest file, which may be the best-covered one in the app; coverage
alone names the thinnest file, which may never change. ``risk-heatmap``
multiplies the three and orders the product, so the rows at the top are files
that keep changing, that no test really executes, and whose tests have failed.

It ranks **attention, not severity**: the score is a product of three
per-run measurements, not a judgement about the code, and one input that was
never measured (no churn ingested, no ok pytest coverage run) makes the score
empty rather than zero. Reading it like a bug count would be a mistake.

Each factor is scaled to its largest value in the result set, so
`risk` = churn x 1/(1 + lines_covered) x (1 + failures) lands between 0 and 2:
a file that never changed scores 0 however thinly covered, and 0 covered lines
with churn sits at the top by construction (1/(1+0) is the largest thinness
there is — for a style or data file, an honest "nothing runs this", not a
verdict). One coverage run decides `lines_covered`, so read it after the
nightly: a partial lane run makes everything else look uncovered.
"""

from __future__ import annotations

from ._shared import PAIR_LINES, pairs_sql
from ._spec import ReportSpec

__all__ = ["REPORTS_RISK"]

REPORTS_RISK: dict[str, ReportSpec] = {
    "risk-heatmap": ReportSpec(
        "Risk heatmap: churn x thin coverage x failure history (backend/app)",
        "Where to add tests next, per backend/app file: churn x thin coverage x failure "
        "history. Ranks attention, not severity: 0 covered lines tops it by design; an empty "
        "cell is not measured, never 0.",
        f"""
        WITH cov_run AS (
            SELECT run_id FROM coverage_runs
            WHERE ok AND coalesce(runner, 'pytest') = 'pytest'
            ORDER BY (collected_at IS NULL), collected_at DESC, run_id DESC
            LIMIT 1),
        {pairs_sql("run_id = (SELECT run_id FROM cov_run)")},
        coverage AS (
            SELECT p.source_file, count(DISTINCT p.nodeid) AS tests_touching,
                   count(DISTINCT g.line) AS lines_covered
            FROM {PAIR_LINES}
            WHERE p.source_file LIKE 'backend/app/%'
            GROUP BY p.source_file),
        failures AS (
            SELECT c.source_file, count(*) AS failures
            FROM test_coverage c
            JOIN test_results tr ON tr.nodeid = c.nodeid
            WHERE c.run_id = (SELECT run_id FROM cov_run)
              AND lower(tr.outcome) IN ('failed', 'fail', 'error')
              AND c.source_file LIKE 'backend/app/%'
            GROUP BY c.source_file),
        churn AS (
            SELECT source_file, commits FROM file_churn
            WHERE source_file LIKE 'backend/app/%'),
        files AS (
            SELECT source_file FROM churn
            UNION SELECT source_file FROM coverage),
        gates AS (
            SELECT EXISTS (SELECT run_id FROM cov_run) AS has_coverage,
                   EXISTS (SELECT 1 FROM test_results) AS has_results,
                   EXISTS (SELECT 1 FROM file_churn) AS has_churn),
        scored AS (
            SELECT f.source_file,
                   CASE WHEN g.has_churn THEN coalesce(ch.commits, 0) END AS commits,
                   CASE WHEN g.has_coverage THEN coalesce(cv.tests_touching, 0) END
                       AS tests_touching,
                   CASE WHEN g.has_coverage THEN coalesce(cv.lines_covered, 0) END
                       AS lines_covered,
                   CASE WHEN g.has_coverage AND g.has_results
                        THEN coalesce(fa.failures, 0) END AS failures
            FROM files f
            CROSS JOIN gates g
            LEFT JOIN churn ch USING (source_file)
            LEFT JOIN coverage cv USING (source_file)
            LEFT JOIN failures fa USING (source_file))
        SELECT source_file, commits, tests_touching, lines_covered, failures,
               round(
                   commits / greatest(max(commits) OVER (), 1)
                   * (1.0 / (1 + lines_covered))
                       / max(1.0 / (1 + lines_covered)) OVER ()
                   * (1 + failures / greatest(max(failures) OVER (), 1)),
                   4) AS risk
        FROM scored
        ORDER BY risk DESC NULLS LAST, source_file
        LIMIT $limit
        """,  # noqa: S608 - in-package SQL fragment, values are bound
        (
            "source_file",
            "commits",
            "tests_touching",
            "lines_covered",
            "failures",
            "risk",
        ),
    ),
}
