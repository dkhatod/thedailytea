"""What the report specs share: the SQL doctrine every spec interpolates.

The package grew the doctrine before it grew a place to keep it. "A run counts
as a window member only when it really decided most of what it ran" existed as
four hand-copied CTE chains in ``budget.py`` and ``quality.py``, and the
coverage line-range expansion as two copies in ``routes.py`` and ``risk.py``.
Copies drift: the next edit to the floor lands in three specs and the fourth
silently answers a different question, and nothing fails. These are the single
definitions.

Every fragment is SQL *text*, not a query, written for a spec's 8-space
indent: ``COMPLETE_RUNS`` starts right after ``WITH `` and ``pairs_sql`` /
``PAIR_LINES`` are interpolated at the same indent by an f-string, so the
rendered SQL still reads like the hand-written CTE list it replaces.

The renderer's per-report data (``DEFAULT_LIMITS`` and ``EMPTY_NOTES``) is the
other half of the catalogue and lives beside this in ``_catalogue.py``.
"""

from __future__ import annotations

__all__ = [
    "COMPLETE_RUNS",
    "PAIR_LINES",
    "TEST_RUNS",
    "pairs_sql",
]

#: Which ``runs`` rows are *test* runs. A receipt row (``lake_receipts.STAGE =
#: 'receipt'``) is one guarded command and carries no ``test_results``; a window
#: that lets one in picks a receipt as its newest run and starves every report
#: that joins ``test_results`` (16 Dec: 1 393 receipts against 28 real runs, five
#: run-window reports answered 0 rows). Every CTE that picks runs for test
#: results applies this predicate — one rule, one owner; ``lake.prune_lake``
#: applies the same exclusion for retention.
TEST_RUNS = "stage IS DISTINCT FROM 'receipt'"

#: The completeness floor, as the three CTEs that implement it: ``run_sizes``
#: (results and decided results per run), ``lake_max`` (the largest run) and
#: ``complete_runs`` (``run_id, started_at``). A window member must carry at
#: least one decided result, decide at least 80% of its results, and be at
#: least 25% of the largest run's size — so a truncated, aborted or tiny probe
#: run cannot manufacture or mask a rate. The size floor is relative, not
#: absolute, so a uniformly small lake still qualifies. Insert as
#: ``WITH {COMPLETE_RUNS}, <the report's own CTEs>``.
COMPLETE_RUNS = f"""run_sizes AS (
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
            -- Relative size floor (>=25% of the largest run in the lake):
            -- tiny probe/handshake runs (1-40 results beside 3.6k-5.3k full
            -- runs) pooled as full window members manufacture/mask p95
            -- drift. Relative, not absolute, so uniformly small seeded
            -- lakes still qualify.
            WHERE c.decided >= 1 AND c.decided >= 0.8 * c.n
              AND c.n >= 0.25 * m.max_n AND {TEST_RUNS})"""  # noqa: S608 - in-package SQL fragment

#: One row per covered line of a ``pairs`` row. The two callers count and
#: filter differently, but the expansion from a ``(start, end)`` pair to its
#: lines is the same expression, and the one that disagrees is wrong.
PAIR_LINES = "pairs p, generate_series(p.line_start, p.line_end) AS g(line)"


def pairs_sql(*conditions: str) -> str:
    """The ``pairs`` CTE: one row per (file, test, start, end) line range.

    ``test_coverage.line_ranges`` is a flat ``[start, end, start, end, ...]``
    list, so the odd indices are starts and the index arithmetic is the part
    worth writing once. A range that runs off the list or ends before it
    starts is dropped rather than handed to ``generate_series``. Extra
    ``conditions`` narrow which coverage rows count (one run, a minimum list
    length) and are ANDed on after that floor.
    """
    where = "\n              AND ".join(("line_ranges[i + 1] >= line_ranges[i]", *conditions))
    return f"""pairs AS (
            SELECT source_file, nodeid, line_ranges[i] AS line_start,
                   line_ranges[i + 1] AS line_end
            FROM test_coverage, range(1, len(line_ranges), 2) AS idx(i)
            WHERE {where})"""  # noqa: S608 - in-package SQL fragment, values are bound
