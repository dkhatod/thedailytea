"""What a selection cost: ``selection_runs`` joined to the test-bearing run it performed.

The join is on ``run_id`` and the selected file. A verify-changed row stores the selected test
**files** in ``selected_nodeids`` (or nodeid-shaped entries / ``./``-prefixed paths — normalised
to a bare file here, since ``test_results.file`` is a repo-relative path). The report answers one
question per verify-changed selection row, newest first:

- ``run_id`` / ``pr`` / ``mode`` — the recorded selection key (``pr`` matters: the PK is
  ``(run_id, pr)``) and the route (``verify-changed:selected`` or ``verify-changed:fallback``);
- ``selected_files`` — entries in ``selected_nodeids`` (what the selection asked for);
- ``selected_tests`` — matched results that carry a timing (``total_us``/``total_ms``);
- ``results`` — matched result rows, timed or not (a skipped test is still a result);
- ``selected_ms`` — summed ``total_ms`` of the selected tests;
- ``suite_ms`` — summed ``total_ms`` of every result in the same run (the share denominator);
- ``share_pct`` — ``selected_ms`` as a percentage of ``suite_ms``;
- ``worst3`` — the three selected files with the largest summed ``total_ms``;
- ``status`` — ``measured`` when the row joins a **test-bearing** run with ``test_results``;
  ``not measured`` when the row's run is a receipt (no per-test rows by contract), missing, or a
  ``sel-…`` selection id (no observed run).

The receipt exclusion is ``_shared.TEST_RUNS``, the one owner of "a run that carries tests" (the
doctrine test scans this module's template for it). Shadow-selector rows (``mode``
``coverage``/``fallback``/``all``) store nodeids and a ``sel-…`` id that is not a run, so they are
not part of this report; a verify-changed row with no test-bearing run is shown *not measured*,
never dropped and never a zero cost. Empty means no verify-changed selection was recorded, not a
free one.
"""

from __future__ import annotations

from ._shared import TEST_RUNS
from ._spec import ReportSpec

__all__ = ["REPORTS_SELECTION"]

REPORTS_SELECTION: dict[str, ReportSpec] = {
    "selection-cost": ReportSpec(
        "Selection cost (verify-changed selection vs its run)",
        "Per verify-changed selection row joined to its test-bearing run's results: selected "
        "files/timed tests, selected ms vs the run's test ms, share, worst 3 files, pr; newest "
        "first.",
        f"""
        WITH selected AS (
            SELECT s.run_id, s.pr, s.mode, s.created_at, s.selected_nodeids,
                   len(s.selected_nodeids) AS selected_files, r.run_id AS test_run_id
            FROM selection_runs s
            LEFT JOIN runs r ON r.run_id = s.run_id AND {TEST_RUNS}
            WHERE s.mode LIKE 'verify-changed:%'),
        entries AS (
            SELECT DISTINCT sel.run_id, sel.pr,
                   regexp_replace(split_part(u.e, '::', 1), '^\\./', '') AS file
            FROM selected sel, unnest(sel.selected_nodeids) AS u(e)
            WHERE sel.test_run_id IS NOT NULL),
        matched AS (
            SELECT e.run_id, e.pr, e.file, tr.nodeid,
                   coalesce(tr.total_us / 1000.0, tr.total_ms) AS ms
            FROM entries e
            JOIN test_results tr
              ON tr.run_id = e.run_id
             AND regexp_replace(tr.file, '^\\./', '') = e.file),
        per_file AS (
            SELECT run_id, pr, file, sum(ms) AS file_ms
            FROM matched GROUP BY run_id, pr, file),
        ranked AS (
            SELECT *, row_number() OVER (PARTITION BY run_id, pr
                                         ORDER BY file_ms DESC NULLS LAST, file) AS rk
            FROM per_file),
        worst AS (
            SELECT run_id, pr,
                   string_agg(printf('%s %.0fms', file, coalesce(file_ms, 0)), ', ' ORDER BY rk)
                       AS worst3
            FROM ranked WHERE rk <= 3 GROUP BY run_id, pr),
        per_sel AS (
            SELECT run_id, pr, count(*) AS results, count(ms) AS selected_tests,
                   coalesce(sum(ms), 0) AS selected_ms
            FROM matched GROUP BY run_id, pr),
        run_totals AS (
            SELECT tr.run_id, sum(coalesce(tr.total_us / 1000.0, tr.total_ms)) AS suite_ms,
                   count(*) AS n
            FROM test_results tr GROUP BY tr.run_id),
        measured AS (
            SELECT sel.*, rt.suite_ms, rt.n AS run_results,
                   sel.test_run_id IS NOT NULL AND coalesce(rt.n, 0) > 0 AS ok
            FROM selected sel
            LEFT JOIN run_totals rt ON rt.run_id = sel.run_id)
        SELECT m.run_id, m.pr, m.mode, m.selected_files,
               CASE WHEN m.ok THEN ps.selected_tests END AS selected_tests,
               CASE WHEN m.ok THEN coalesce(ps.results, 0) END AS results,
               CASE WHEN m.ok THEN round(coalesce(ps.selected_ms, 0), 1) END AS selected_ms,
               CASE WHEN m.ok THEN round(m.suite_ms, 1) END AS suite_ms,
               CASE WHEN m.ok AND m.suite_ms > 0 AND m.selected_files > 0 THEN
                    round(100.0 * coalesce(ps.selected_ms, 0) / m.suite_ms, 1)
               END AS share_pct,
               CASE WHEN m.ok THEN w.worst3 END AS worst3,
               CASE WHEN m.ok THEN 'measured' ELSE 'not measured' END AS status
        FROM measured m
        LEFT JOIN per_sel ps ON ps.run_id = m.run_id AND ps.pr = m.pr
        LEFT JOIN worst w ON w.run_id = m.run_id AND w.pr = m.pr
        ORDER BY m.created_at DESC NULLS LAST, m.run_id DESC, m.pr DESC
        LIMIT $limit
        """,  # noqa: S608 - in-package SQL fragment, values are bound
        (
            "run_id",
            "pr",
            "mode",
            "selected_files",
            "selected_tests",
            "results",
            "selected_ms",
            "suite_ms",
            "share_pct",
            "worst3",
            "status",
        ),
    ),
}
