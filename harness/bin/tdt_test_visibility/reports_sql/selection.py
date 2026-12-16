"""What a selection cost: ``selection_runs`` joined to its own run's ``test_results``.

The join is on ``run_id`` and ``file``: a verify-changed row stores the selected test
**files** in ``selected_nodeids``, and ``test_results.file`` is the path a run measured.
The report answers one question per selection row — how much of that run the selection
carried — newest first:

- ``selected_files`` — entries in ``selected_nodeids`` (what the selection asked for);
- ``selected_tests`` — matched results that carry a timing (``total_us``/``total_ms``);
- ``results`` — matched result rows, timed or not (a skipped test is still a result);
- ``selected_ms`` — summed ``total_ms`` of the selected tests;
- ``suite_ms`` — summed ``total_ms`` of every result in the same run (the share denominator);
- ``share_pct`` — ``selected_ms`` as a percentage of ``suite_ms``;
- ``worst3`` — the three selected files with the largest summed ``total_ms``.

A receipt run carries no per-test rows, so a selection row joined to one is excluded rather than
shown as a zero cost; shadow-selector rows (``mode`` ``coverage``/``fallback``/``all``) store
nodeids and a ``sel-…`` id that is not a run, so they fail the join on purpose. Empty means not
measured, never free.
"""

from __future__ import annotations

from ._spec import ReportSpec

__all__ = ["REPORTS_SELECTION"]

REPORTS_SELECTION: dict[str, ReportSpec] = {
    "selection-cost": ReportSpec(
        "Selection cost (verify-changed selection vs its run)",
        "Per selection row joined to its run's results: selected files and timed tests, "
        "selected ms against the run's test ms, share of the run, worst 3 files; newest first.",
        """
        WITH selected AS (
            SELECT s.run_id, s.pr, s.mode, s.created_at, s.selected_nodeids,
                   len(s.selected_nodeids) AS selected_files
            FROM selection_runs s
            JOIN runs r ON r.run_id = s.run_id
            WHERE coalesce(r.stage, '') <> 'receipt'),
        run_totals AS (
            SELECT tr.run_id,
                   sum(coalesce(tr.total_us / 1000.0, tr.total_ms)) AS suite_ms
            FROM test_results tr
            GROUP BY tr.run_id),
        per_file AS (
            SELECT sel.run_id, sel.pr, tr.file,
                   coalesce(sum(coalesce(tr.total_us / 1000.0, tr.total_ms)), 0) AS file_ms
            FROM selected sel
            JOIN test_results tr
              ON tr.run_id = sel.run_id
             AND list_contains(sel.selected_nodeids, tr.file)
            GROUP BY sel.run_id, sel.pr, tr.file),
        ranked_files AS (
            SELECT *, row_number() OVER (PARTITION BY run_id, pr
                                         ORDER BY file_ms DESC, file) AS rk
            FROM per_file),
        worst AS (
            SELECT run_id, pr,
                   string_agg(printf('%s %.0fms', file, file_ms), ', ' ORDER BY rk) AS worst3
            FROM ranked_files
            WHERE rk <= 3
            GROUP BY run_id, pr),
        per_row AS (
            SELECT sel.run_id, sel.pr, sel.mode, sel.created_at, sel.selected_files,
                   count(*) FILTER (
                       WHERE coalesce(tr.total_us / 1000.0, tr.total_ms) IS NOT NULL
                   ) AS selected_tests,
                   count(*) AS results,
                   coalesce(sum(coalesce(tr.total_us / 1000.0, tr.total_ms)), 0) AS selected_ms
            FROM selected sel
            JOIN test_results tr
              ON tr.run_id = sel.run_id
             AND list_contains(sel.selected_nodeids, tr.file)
            GROUP BY sel.run_id, sel.pr, sel.mode, sel.created_at, sel.selected_files)
        SELECT pr.run_id, pr.mode, pr.selected_files, pr.selected_tests, pr.results,
               round(pr.selected_ms, 1) AS selected_ms,
               round(rt.suite_ms, 1) AS suite_ms,
               CASE WHEN rt.suite_ms > 0
                    THEN round(100.0 * pr.selected_ms / rt.suite_ms, 1) END AS share_pct,
               w.worst3
        FROM per_row pr
        LEFT JOIN run_totals rt USING (run_id)
        LEFT JOIN worst w USING (run_id, pr)
        ORDER BY pr.created_at DESC NULLS LAST, pr.run_id DESC, pr.pr DESC
        LIMIT $limit
        """,
        (
            "run_id",
            "mode",
            "selected_files",
            "selected_tests",
            "results",
            "selected_ms",
            "suite_ms",
            "share_pct",
            "worst3",
        ),
    ),
}
