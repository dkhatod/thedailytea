"""Canned reports over the product's own runtime spans.

`TDT_PERFORMANCE_DIR` on the API writes one `product_spans` row per HTTP
request; `observe ingest` copies them into the same lake as the test runs. So
these two reports answer what a reader feels, not what a suite took:

- `product-latency` — which routes are slow now, per route, and how much
  slower than that route's own previous window. The comparison is each
  route against itself, so one slow-but-rare route cannot make everything
  else look fine, and a route that got 3x slower is visible even when it is
  still the fastest route in the app.
- `n-plus-one` — which routes spend a round trip per row they return. The
  reader waits for every query; `queries_per_row` near 1.0 with a high query
  count is the shape of a loop that fetches what one query should have.

There is no "run" in the product, so a window here is a count of *requests
per route* (`--runs-window`, default 20; widen it — 200+ — before trusting
p99). Both reports are read-only and empty when the API never ran with the
setting on: an empty table means "not measured", never "fast".
"""

from __future__ import annotations

from ._spec import ReportSpec

__all__ = ["REPORTS_PRODUCT"]

REPORTS_PRODUCT: dict[str, ReportSpec] = {
    "product-latency": ReportSpec(
        "Product latency by route (p50/p95/p99, window vs prior)",
        "Per route template: request count, p50/p95/p99 ms and queries per request over the "
        "newest N requests, beside the N before them (p95 vs prior p95). Worst p95 first; a "
        "blank prior column means insufficient history for that route. Empty means no product "
        "spans in the lake: the API never ran with TDT_PERFORMANCE_DIR set, or nothing was "
        "ingested — not that the product is fast.",
        """
        WITH ranked AS (
            SELECT route, method, duration_ms, query_count,
                   row_number() OVER (PARTITION BY route, method
                                      ORDER BY ended_unix_ms DESC, span_id DESC) AS seq
            FROM product_spans),
        recent AS (SELECT * FROM ranked WHERE seq <= $runs_window),
        prior AS (SELECT * FROM ranked
                  WHERE seq > $runs_window AND seq <= 2 * $runs_window),
        current_window AS (
            SELECT route, method, count(*) AS requests,
                   quantile_cont(duration_ms, 0.50) AS p50_ms,
                   quantile_cont(duration_ms, 0.95) AS p95_ms,
                   quantile_cont(duration_ms, 0.99) AS p99_ms,
                   median(query_count) AS queries_per_request
            FROM recent GROUP BY route, method),
        previous_window AS (
            SELECT route, method, count(*) AS prior_requests,
                   quantile_cont(duration_ms, 0.95) AS prior_p95_ms
            FROM prior GROUP BY route, method)
        SELECT c.route, c.method, c.requests,
               round(c.p50_ms, 1) AS p50_ms,
               round(c.p95_ms, 1) AS p95_ms,
               round(c.p99_ms, 1) AS p99_ms,
               round(c.queries_per_request, 1) AS queries_per_request,
               coalesce(p.prior_requests, 0) AS prior_requests,
               round(p.prior_p95_ms, 1) AS prior_p95_ms,
               round(c.p95_ms / nullif(p.prior_p95_ms, 0), 2) AS p95_vs_prior
        FROM current_window c LEFT JOIN previous_window p USING (route, method)
        ORDER BY c.p95_ms DESC, c.route LIMIT $limit
        """,
        (
            "route",
            "method",
            "requests",
            "p50_ms",
            "p95_ms",
            "p99_ms",
            "queries_per_request",
            "prior_requests",
            "prior_p95_ms",
            "p95_vs_prior",
        ),
    ),
    "n-plus-one": ReportSpec(
        "N+1 queries by route",
        "Routes averaging more than 10 queries per request over at least 3 requests, worst "
        "first, with the rows and bytes those queries returned. queries_per_row near 1 means "
        "one round trip per row: the reader waits for a loop that one query could serve. Empty "
        "means no route crossed the threshold (or no product spans are in the lake: the API "
        "never ran with TDT_PERFORMANCE_DIR set); a route seen once is insufficient history "
        "and is never flagged. The 10-query threshold is a SQL constant, changed by a reviewed "
        "reports_sql edit, not a knob.",
        """
        WITH per_route AS (
            SELECT route, method, count(*) AS requests,
                   median(query_count) AS queries_per_request,
                   max(query_count) AS max_queries,
                   median(rows_returned) AS rows_per_request,
                   median(response_bytes) AS bytes_per_request,
                   quantile_cont(duration_ms, 0.95) AS p95_ms
            FROM product_spans
            GROUP BY route, method
            HAVING count(*) >= 3)
        SELECT route, method, requests,
               round(queries_per_request, 1) AS queries_per_request,
               max_queries,
               round(rows_per_request, 1) AS rows_per_request,
               round(queries_per_request / greatest(coalesce(rows_per_request, 0), 1), 2)
                   AS queries_per_row,
               round(bytes_per_request, 0) AS bytes_per_request,
               round(p95_ms, 1) AS p95_ms
        FROM per_route
        WHERE queries_per_request > 10
        ORDER BY queries_per_request DESC, route LIMIT $limit
        """,
        (
            "route",
            "method",
            "requests",
            "queries_per_request",
            "max_queries",
            "rows_per_request",
            "queries_per_row",
            "bytes_per_request",
            "p95_ms",
        ),
    ),
}
