"""N+1 queries by route: routes that spend a round trip per row they return.

Split out of `product.py` (which sat at its recorded budget) so each product-spans report
can grow in its own module; `product.py` imports it back into `REPORTS_PRODUCT`.
"""

from __future__ import annotations

from ._spec import ReportSpec

__all__ = ["REPORTS_N_PLUS_ONE"]

REPORTS_N_PLUS_ONE: dict[str, ReportSpec] = {
    "n-plus-one": ReportSpec(
        "N+1 queries by route",
        "Routes averaging over 10 queries per request across at least 3 requests, worst first: "
        "queries_per_row near 1 is the N+1 shape, one round trip per row. A route seen once is "
        "insufficient history.",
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
        ORDER BY queries_per_request DESC, route, method LIMIT $limit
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
