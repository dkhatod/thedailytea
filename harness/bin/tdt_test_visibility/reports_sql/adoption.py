"""The one adoption report: the lake answers what the raw JSONL answers, or it refuses by name.

`scripts/adoption.py` reads `receipts.jsonl`. This report reads the same rows after
`lake_receipts.ingest_receipts` folded them into `visibility.duckdb`, and it exists for one reason:
**a number nobody can rebuild from the raw record is not evidence.** Two computations over two
stores, sharing one classifier (`commands.py`, which the ingest used to write what this sums), so
agreement is a fact about the lake and disagreement is a named defect in it.

The **refusal** is the point of the `trusted` column: three predicates over the lake's own
accounting, and `—` in every count column while any of them holds. Each is a way this page once
printed a smaller fraction with exit 0 and no sentence saying so:

- **no receipt rows read** -- a lake that has never ingested (or a fresh clone with no lake file).
- **rows whose stored `extra` has no `session`** -- folded by a lake that predates the verdict:
  measured 16 Dec as *1 session* where the raw page printed 88.
- **`rows_stored` < `runs_indexed`** -- the index recorded how many runs it wrote and the lake now
  holds fewer. Measured 16 Dec: `observe ingest` pruned 794 of 994 receipt rows and the denominator
  fell from 89 sessions to 34, silently. `prune_lake` no longer prunes receipt rows (they are the
  index of an append-only record, ~600 bytes each, and `adoption` is an all-time question); this
  clause is the defence if that policy is ever changed back.

`observe report` exits 2 on a refusal (`tablemd.has_refusal`), the same shape `--strict` already
uses for a page that measured nothing. An index that has lost rows is rebuilt, not averaged: the
lake is gitignored and `rm .cache/tdt-visibility/visibility.duckdb && make visibility-ingest` is the
whole repair.

Columns, in the order a reader checks them:

- ``window_from``/``window_to`` -- the period these rows are a fraction *of*.
- ``trusted`` -- `yes`, or `REFUSED: <why>`. Never a silent 0 and never a silent fraction.
- ``rows``/``rows_stored``/``unparsed`` -- what the file held, what the lake kept (byte-identical
  receipts fold into one run by the lake's own idempotence rule), and what no longer parsed.
- ``sessions``/``guarded_sessions``/``scoped_sessions``/``denominator`` -- the fraction and its
  denominator. Every one of them `—` while refused.
- ``bytes_out``/``bytes_out_null``/``bytes_out_absent`` -- the guard's measurement, the runs where
  it could not measure (a terminal or a pipe: `null`, never `0`), and the rows written before the
  field existed. Three numbers, because `0 measured` alone cannot say which of the three it means.
- ``schemas``/``classes`` -- the versions and the kinds of run this denominator is made of: an
  unknown value is printed, not pooled.
"""

from __future__ import annotations

from ._spec import ReportSpec

#: What the ingest stored per receipt (`commands.index_fields`); the report reads it rather than
#: recomputing it, so the two stores agree by construction rather than by luck.
_RECEIPTS = """
        receipts AS (
            SELECT r.run_id, r.started_at,
                   json_extract_string(e.extra, '$.session') AS session,
                   json_extract_string(e.extra, '$.class') AS class,
                   json_extract_string(e.extra, '$.bytes_out_state') AS bytes_state,
                   TRY_CAST(json_extract(e.extra, '$.schema_version') AS BIGINT) AS schema_version,
                   TRY_CAST(json_extract(e.extra, '$.scoped') AS BOOLEAN) AS scoped,
                   TRY_CAST(json_extract(e.extra, '$.kit_corroborated') AS BOOLEAN) AS guarded
            FROM runs r JOIN env_snapshots e USING (run_id)
            WHERE r.stage = 'receipt'),
        per_session AS (
            SELECT session, count(*) AS commands, bool_or(scoped) AS scoped,
                   bool_or(guarded) AS guarded
            FROM receipts GROUP BY session)
"""

#: The one refusal predicate. `session` is NULL exactly when the stored `extra` carries no session,
#: i.e. when the row was folded by a lake that predates the verdict -- `commands.session_of` always
#: returns a string, so a NULL here is never a legitimate value.
_VERDICT = """
        counts AS (
            SELECT s.rows_read, s.unparsed, s.window_from, s.window_to,
                   (SELECT count(*) FROM receipts) AS rows_stored,
                   (SELECT count(*) FROM receipts WHERE session IS NULL) AS unindexed,
                   coalesce((SELECT sum(runs_indexed) FROM receipt_sources), 0) AS runs_indexed,
                   (SELECT count(*) FROM per_session) AS sessions,
                   (SELECT count(*) FROM per_session WHERE guarded) AS guarded_sessions,
                   (SELECT count(*) FROM per_session WHERE scoped) AS scoped_sessions,
                   (SELECT count(*) FROM receipts WHERE bytes_state = 'measured')
                       AS bytes_out,
                   (SELECT count(*) FROM receipts WHERE bytes_state = 'unmeasurable')
                       AS bytes_out_null,
                   (SELECT count(*) FROM receipts WHERE bytes_state = 'absent')
                       AS bytes_out_absent,
                   coalesce((SELECT string_agg(DISTINCT coalesce(CAST(schema_version AS VARCHAR),
                       'none'), ', ' ORDER BY coalesce(CAST(schema_version AS VARCHAR), 'none'))
                       FROM receipts), '—') AS schemas,
                   coalesce((SELECT string_agg(DISTINCT class, ', ' ORDER BY class) FROM receipts),
                       '—') AS classes
            FROM sources s),
        judged AS (
            SELECT c.*,
                   CASE WHEN c.rows_read = 0 THEN 'REFUSED: no receipt rows read'
                        WHEN c.unindexed > 0 THEN 'REFUSED: ' || c.unindexed
                            || ' row(s) ingested before the verdict; rebuild the lake'
                        WHEN c.rows_stored < c.runs_indexed THEN 'REFUSED: '
                            || (c.runs_indexed - c.rows_stored)
                            || ' indexed row(s) are gone from the lake (a prune or a delete);'
                            || ' rebuild the lake'
                        ELSE 'yes' END AS trusted
            FROM counts c)
"""


def _maybe(source: str, alias: str = "") -> str:
    """`—` for a count that cannot be trusted, the number otherwise: one rule, every column."""
    return (
        f"CASE WHEN trusted = 'yes' THEN CAST({source} AS VARCHAR) ELSE '—' END"
        f" AS {alias or source}"
    )


REPORTS_ADOPTION: dict[str, ReportSpec] = {
    "receipt-adoption": ReportSpec(
        "Adoption (guarded runs, from the lake)",
        "The same fraction scripts/adoption.py prints from receipts.jsonl, from the lake, with "
        "its window, denominator, refusals, and the bytes it did and could not measure.",
        f"""
        WITH {_RECEIPTS},
        sources AS (
            SELECT coalesce(sum(rows), 0) AS rows_read, coalesce(sum(unparsed), 0) AS unparsed,
                   min(first_ts) AS window_from, max(last_ts) AS window_to
            FROM receipt_sources),
        {_VERDICT}
        SELECT window_from, window_to, trusted,
               CASE WHEN trusted = 'yes' THEN CAST(rows_read AS VARCHAR) ELSE '—' END AS rows,
               {_maybe("rows_stored")},
               {_maybe("sessions")},
               {_maybe("guarded_sessions")},
               {_maybe("scoped_sessions")},
               {_maybe("sessions", "denominator")},
               {_maybe("unparsed")},
               {_maybe("bytes_out")},
               {_maybe("bytes_out_null")},
               {_maybe("bytes_out_absent")},
               schemas, classes
        FROM judged
        """,  # noqa: S608 - in-package SQL fragment, values are bound
        (
            "window_from",
            "window_to",
            "trusted",
            "rows",
            "rows_stored",
            "sessions",
            "guarded_sessions",
            "scoped_sessions",
            "denominator",
            "unparsed",
            "bytes_out",
            "bytes_out_null",
            "bytes_out_absent",
            "schemas",
            "classes",
        ),
        # An all-time fraction over a lake file that does not exist is not `0 of 0`: it is "nothing
        # has been ingested" -- the shape a fresh clone has.
        refuses_without_lake=True,
    ),
}
