"""Canned reports that join the product's runtime to the test evidence.

`product_spans` says what a reader waits for and `test_coverage` says what a
test touched; the two tables share no key. `route_owners` supplies it — derived
from the FastAPI app at ingest (`route_map.py`), never a hand-kept table — so
these two reports can be plain SQL like every other spec and `observe sql` can
reproduce the join by hand.

- `route-risk` — per observed (route, method): p95, requests, queries per
  request, queries per row, then the handler module's covered lines, the tests
  that touch it and their failures. Slow or N+1 routes whose module is
  uncovered or thinly tested rank first: that is the route to write a test for.
  The `risk` cell is a comma-joined list of causes: `slow` (p95 >= 250 ms),
  `n-plus-one` (> 10 queries per request), `uncovered` (0 covered lines),
  `thin-tests` (under 2 covering tests), `unmapped` (no `route_owners` row: a
  renamed or removed route, unknown rather than uncovered) and `no-coverage`
  (the lake holds no coverage rows at all, so the coverage columns stay blank).
- `blind-spots` — the reverse view: handler modules with no covering test at
  all, ordered by how many routes they own. A module behind three routes and no
  test is a bigger blind spot than one behind a single route. "Covered" means
  any retained coverage row names the module, so retention can bring a module
  back here by pruning the only run that covered it.

Both are read-only, and both are empty when the API never ran with telemetry
on (`TDT_LOCAL_TELEMETRY` off or `TDT_TELEMETRY_DIR` empty): an empty table means
"not measured", never "fast" and never "tested". Thresholds are SQL constants
(`thresholds` below), changed by a reviewed edit to this file, not a parameter.
"""

from __future__ import annotations

from ._shared import PAIR_LINES, TEST_RUNS, pairs_sql
from ._spec import ReportSpec

__all__ = ["REPORTS_ROUTES"]

REPORTS_ROUTES: dict[str, ReportSpec] = {
    "route-risk": ReportSpec(
        "Route risk: slow or N+1 routes beside the tests behind them",
        "Per route: p95, queries per request and per row, its handler module's covered lines, "
        "tests touching it and failures. risk names the cause; with no coverage rows it says "
        "no-coverage, never uncovered.",
        f"""
        WITH thresholds AS (
            SELECT 250.0 AS slow_p95_ms, 10 AS n_plus_one_queries, 2 AS thin_tests),
        traffic AS (
            SELECT route, method, count(*) AS requests,
                   quantile_cont(duration_ms, 0.95) AS p95_ms,
                   median(query_count) AS queries_per_request,
                   median(rows_returned) AS rows_per_request
            FROM product_spans
            GROUP BY route, method),
        {pairs_sql("len(line_ranges) >= 2")},
        covered AS (
            SELECT p.source_file, count(DISTINCT g.line) AS covered_lines,
                   count(DISTINCT p.nodeid) AS tests_touching
            FROM {PAIR_LINES}
            GROUP BY p.source_file),
        newest_runs AS (
            SELECT run_id,
                   row_number() OVER (ORDER BY started_at DESC NULLS LAST, run_id DESC) AS seq
            FROM runs WHERE {TEST_RUNS}),
        failing AS (
            SELECT tc.source_file, count(DISTINCT tr.nodeid) AS failures
            FROM (SELECT DISTINCT source_file, nodeid FROM test_coverage) tc
            JOIN test_results tr ON tr.nodeid = tc.nodeid AND tr.outcome = 'failed'
            JOIN newest_runs nr ON nr.run_id = tr.run_id AND nr.seq <= $runs_window
            GROUP BY tc.source_file),
        recorded AS (SELECT EXISTS (SELECT 1 FROM test_coverage) AS coverage_known),
        judged AS (
            SELECT t.route, t.method, t.requests, t.p95_ms, t.queries_per_request,
                   t.queries_per_request / greatest(coalesce(t.rows_per_request, 0), 1)
                       AS queries_per_row,
                   o.source_file,
                   CASE WHEN o.source_file IS NOT NULL AND r.coverage_known
                        THEN coalesce(c.covered_lines, 0) END AS covered_lines,
                   CASE WHEN o.source_file IS NOT NULL AND r.coverage_known
                        THEN coalesce(c.tests_touching, 0) END AS tests_touching,
                   CASE WHEN o.source_file IS NOT NULL AND r.coverage_known
                        THEN coalesce(f.failures, 0) END AS failures
            FROM traffic t
            LEFT JOIN route_owners o ON o.route = t.route AND o.method = t.method
            LEFT JOIN covered c ON c.source_file = o.source_file
            LEFT JOIN failing f ON f.source_file = o.source_file
            CROSS JOIN recorded r),
        flagged AS (
            SELECT j.*,
                   (j.p95_ms >= th.slow_p95_ms
                    OR j.queries_per_request > th.n_plus_one_queries) AS hot,
                   (j.source_file IS NOT NULL
                    AND (j.covered_lines = 0 OR j.tests_touching < th.thin_tests)) AS blind,
                   th.*
            FROM judged j CROSS JOIN thresholds th)
        SELECT route, method,
               coalesce(nullif(concat_ws(',',
                   CASE WHEN p95_ms >= slow_p95_ms THEN 'slow' END,
                   CASE WHEN queries_per_request > n_plus_one_queries THEN 'n-plus-one' END,
                   CASE WHEN source_file IS NULL THEN 'unmapped' END,
                   CASE WHEN source_file IS NOT NULL AND covered_lines IS NULL
                        THEN 'no-coverage' END,
                   CASE WHEN blind AND covered_lines = 0 THEN 'uncovered' END,
                   CASE WHEN blind AND covered_lines > 0 THEN 'thin-tests' END), ''), 'ok')
                   AS risk,
               round(p95_ms, 1) AS p95_ms,
               requests,
               round(queries_per_request, 1) AS queries_per_request,
               round(queries_per_row, 2) AS queries_per_row,
               covered_lines,
               tests_touching,
               failures,
               source_file
        FROM flagged
        ORDER BY CASE WHEN hot AND blind THEN 0
                      WHEN hot AND source_file IS NULL THEN 1
                      WHEN hot THEN 2
                      WHEN blind THEN 3
                      WHEN source_file IS NULL THEN 4
                      ELSE 5 END,
                 p95_ms DESC, route, method LIMIT $limit
        """,  # noqa: S608 - in-package SQL fragment, values are bound
        (
            "route",
            "method",
            "risk",
            "p95_ms",
            "requests",
            "queries_per_request",
            "queries_per_row",
            "covered_lines",
            "tests_touching",
            "failures",
            "source_file",
        ),
    ),
    "blind-spots": ReportSpec(
        "Blind spots: handler modules no test covers, by routes owned",
        "Handler modules that own at least one route and that no test covers, most routes "
        "owned first, then worst p95: a module behind three routes and no test is the bigger "
        "blind spot.",
        """
        WITH traffic AS (
            SELECT route, method, count(*) AS requests,
                   quantile_cont(duration_ms, 0.95) AS p95_ms
            FROM product_spans
            GROUP BY route, method),
        blind AS (
            SELECT ro.source_file,
                   count(DISTINCT ro.route || ' ' || ro.method) AS routes,
                   coalesce(sum(t.requests), 0) AS requests,
                   max(t.p95_ms) AS worst_p95_ms
            FROM route_owners ro
            LEFT JOIN traffic t ON t.route = ro.route AND t.method = ro.method
            WHERE NOT EXISTS (
                SELECT 1 FROM test_coverage tc WHERE tc.source_file = ro.source_file)
              AND EXISTS (SELECT 1 FROM test_coverage)
            GROUP BY ro.source_file)
        SELECT source_file, routes, requests, round(worst_p95_ms, 1) AS worst_p95_ms
        FROM blind
        ORDER BY routes DESC, worst_p95_ms DESC NULLS LAST, source_file LIMIT $limit
        """,
        ("source_file", "routes", "requests", "worst_p95_ms"),
    ),
}
