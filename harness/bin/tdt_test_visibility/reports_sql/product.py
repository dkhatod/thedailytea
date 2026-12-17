"""Product-side canned reports: the HTTP latency a reader feels, and the product registry.

`TDT_TELEMETRY_DIR` on the API writes one `product_spans` row per HTTP request;
`observe ingest` copies them into the same lake as the test runs. `product-latency`
answers what a reader feels, not what a suite took: which routes are slow now, per
route, and how much slower than that route's own previous window — the comparison is
each route against itself, so one slow-but-rare route cannot make everything else
look fine, and a route that got 3x slower is visible even when it is still the
fastest route in the app.

The other product-side reports live one module per report (`n_plus_one.py` for the
N+1 query shape, `families.py` for the compose families the worker times) and this
module's `REPORTS_PRODUCT` collects them; `reports_sql/__init__.py` stays the one
import surface. There is no "run" in the product, so a latency window is a count of
*requests per route* (`--runs-window`, default 20; widen it — 200+ — before trusting
p99); an empty table means "not measured", never "fast".
"""

from __future__ import annotations

from ._spec import ReportSpec
from .families import REPORTS_FAMILIES
from .n_plus_one import REPORTS_N_PLUS_ONE

__all__ = ["REPORTS_PRODUCT"]

REPORTS_PRODUCT: dict[str, ReportSpec] = {
    **REPORTS_FAMILIES,
    **REPORTS_N_PLUS_ONE,
    "product-latency": ReportSpec(
        "Product latency by route (p50/p95/p99, window vs prior)",
        "Per route: requests, p50/p95/p99 ms and queries per request over the newest N "
        "requests beside the N before (prior p95), worst p95 first; a blank prior column means "
        "insufficient history.",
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
        ORDER BY c.p95_ms DESC, c.route, c.method LIMIT $limit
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
}
