"""Surface usage: which CLI surfaces earned their keep (the prune queue).

``cli._record_usage`` appends one ``report_usage`` row per executed ``report``,
``sql``, ``affected`` or agent-loop route — best-effort, names only, never the
SQL text or params (``lake.record_report_usage``). Nothing read those rows
back, so an unused surface could never be pruned on evidence and the harness
could only grow. This report is the reader.

Two claims a human acts on:

- **The order is the queue.** Surfaces never recorded come first, then
  undated ones, then the stalest, so the top of the page (delete candidates)
  and the bottom (healthy surfaces) are different decisions. The window is a
  fixed 90-day SQL constant — ``$runs_window`` counts runs, not days, so it is
  deliberately not read here.
- **Expected is derived, never copied.** The expected set comes from the CLI's
  own registries at build time: every ``observe report`` name (the caller
  passes the registry, so a new report appears without editing this file),
  every ``agentloop.ROUTES`` name, plus the two surfaces ``cli.py`` records by
  hand (``sql``, ``affected``). A copied list would go stale silently, and a
  stale prune queue is worse than none: it hides exactly the surfaces added
  after the copy. The cost is that ``agentloop`` is imported with this
  package — it must stay report-free, because it is imported while
  ``reports_sql`` is still being built.

Verdicts are honest three ways: ``used`` (≥1 invocation inside the window),
``cold`` (never recorded, or last recorded before it) and ``unknown`` (rows
exist but carry no timestamp, so they cannot be aged — never a zero). A lake
written before the table existed has no ``report_usage`` at all; the report
then renders the lake's own "no lake data yet" page naming the missing table
rather than inventing zero rows (``reports.run_report`` renders a failed query
that way by contract).
"""

from __future__ import annotations

from collections.abc import Iterable

from ..agentloop import ROUTES
from ._spec import ReportSpec

__all__ = ["REPORT_NAME", "build", "expected_surfaces"]

REPORT_NAME = "surface-usage"

#: Days of usage that count as "in the window" (a reviewed reports_sql edit).
WINDOW_DAYS = 90

_REPORT_SURFACE = "report"
_ROUTE_SURFACE = "route"
#: Surfaces cli.py records by hand: no registry owns their names.
_CLI_SURFACES = (("sql", "sql"), ("affected", "affected"))

_COLUMNS = ("surface", "name", "expected", "verdict", "invocations", "last_used", "first_used")

_DESCRIPTION = (
    "Which CLI surfaces were actually invoked, from the report_usage rows cli.py "
    "appends per executed report/sql/affected/agent-loop route (best-effort, names "
    "only). invocations counts every recorded row; last_used and first_used are ages "
    "in days. verdict: 'used' = at least one invocation inside the 90-day window, "
    "'cold' = never recorded or last recorded before it, 'unknown' = rows exist "
    "without a timestamp, so they cannot be aged (never a zero). expected=yes marks a "
    "surface that exists in code; that set is derived from the CLI registries when "
    "this report is built, so it cannot go stale. 90 days is a SQL constant, changed "
    "by a reviewed reports_sql edit, not a knob ($runs_window counts runs, not days, "
    "and is not read here). Order: never recorded first, then undated, then stalest — "
    "the top of the page is the prune queue, reviewed quarterly. A lake without the "
    "table (pre-telemetry) reads 'no lake data yet': unknown, not zeros."
)

_SQL = """
        WITH clock AS (SELECT now() AT TIME ZONE 'UTC' AS now_utc),
        expected (surface, name) AS (VALUES {expected}),
        recorded AS (
            SELECT surface, name, count(*) AS invocations,
                   count(*) FILTER (WHERE invoked_at IS NULL) AS undated,
                   count(*) FILTER (
                       WHERE invoked_at >= (SELECT now_utc - INTERVAL {days} DAY FROM clock)
                   ) AS in_window,
                   min(invoked_at) AS first_at,
                   max(invoked_at) AS last_at
            FROM report_usage
            GROUP BY surface, name),
        sides AS (
            SELECT coalesce(e.surface, r.surface) AS surface,
                   coalesce(e.name, r.name) AS name,
                   e.name IS NOT NULL AS expected,
                   r.invocations, r.undated, r.in_window, r.first_at, r.last_at
            FROM expected e
            FULL OUTER JOIN recorded r ON e.surface = r.surface AND e.name = r.name),
        page AS (
            SELECT surface, name,
                   CASE WHEN expected THEN 'yes' ELSE 'no' END AS expected,
                   CASE WHEN in_window > 0 THEN 'used'
                        WHEN undated > 0 THEN 'unknown'
                        ELSE 'cold' END AS verdict,
                   coalesce(invocations, 0) AS invocations,
                   date_diff('day', last_at, (SELECT now_utc FROM clock)) AS last_used,
                   date_diff('day', first_at, (SELECT now_utc FROM clock)) AS first_used
            FROM sides)
        SELECT * FROM page
        -- The queue, not a popularity table: never recorded first (NULL age),
        -- then un-ageable evidence, then the stalest; used surfaces last.
        ORDER BY verdict = 'used', verdict = 'unknown',
                 last_used DESC NULLS FIRST, surface, name
        LIMIT $limit
        """


def expected_surfaces(report_names: Iterable[str]) -> tuple[tuple[str, str], ...]:
    """Every surface that exists in code, as ``(surface, name)`` pairs.

    ``report_names`` comes from the caller's own registry; the agent-loop
    routes are read here so a new route needs no edit. Sorted within each
    group, which keeps the generated SQL stable and reviewable.
    """
    pairs = [(_REPORT_SURFACE, name) for name in sorted(report_names)]
    pairs += [(_ROUTE_SURFACE, name) for name in sorted(ROUTES)]
    return tuple(pairs) + _CLI_SURFACES


def _literal(value: str) -> str:
    """Quote a surface name for the VALUES list (names come from code)."""
    return "'" + value.replace("'", "''") + "'"


def build(report_names: Iterable[str]) -> ReportSpec:
    """The ``surface-usage`` spec, with the expected set already expanded."""
    # dict.fromkeys: a duplicated pair would fan out the full outer join below.
    surfaces = dict.fromkeys(expected_surfaces(report_names))
    values = ", ".join(f"({_literal(surface)}, {_literal(name)})" for surface, name in surfaces)
    return ReportSpec(
        "Surface usage (never-recorded first, then stalest: the prune queue)",
        _DESCRIPTION,
        _SQL.format(expected=values, days=WINDOW_DAYS),
        _COLUMNS,
    )
