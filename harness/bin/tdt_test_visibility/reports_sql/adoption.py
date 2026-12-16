"""The one adoption report: the lake answers what the raw JSONL answers, or shows why not.

`scripts/adoption.py` reads `receipts.jsonl` directly. This report reads the same rows after
`lake_receipts.ingest_receipts` folded them into `visibility.duckdb`, and it exists for one reason:
**a number nobody can rebuild from the raw record is not evidence.** Two computations over two
stores, sharing one classifier (`tdt_test_visibility/commands.py`, which the ingest used to write
what this sums), so agreement is a fact about the lake and disagreement is a named defect in it.

The columns are the denominator, in the order a reader checks them:

- ``window_from``/``window_to`` -- the period these rows are a fraction *of*. A rate without one is
  a number about a file that was still growing while it was read.
- ``rows``/``rows_stored``/``unparsed`` -- what the file held, what the lake kept, and what was
  lost. The two row counts differ by byte-identical receipts, which the lake folds into one run by
  its own idempotence rule: a page that printed only the stored count would understate its own
  denominator, and one that printed only the file's would hide the fold. ``unparsed`` comes from
  ``receipt_sources``, the ingest's own index: the lake only ever saw the good rows, so without
  that row it could not state how many left.
- ``sessions`` -- distinct receipt identities (`lane`, else `branch`, else one `(detached)`).
- ``guarded_sessions`` -- sessions whose night holds a row whose `kit` the command corroborates.
- ``scoped_sessions`` -- sessions that reached for the newer form of a command pair.
- ``class``/``bytes_measured`` -- the two fields the guard writes and nothing else can know
  (`—` and 0 before any guard on this base has written them, which is a fact, not a gap).

Not measured is printed as ``—``, never as 0: an empty lake and a lake where nobody bypassed are
the same green zero on a page that does not carry its denominator.
"""

from __future__ import annotations

from ._spec import ReportSpec

#: The session key `commands.session_of` writes into `env_snapshots.extra` at ingest. The report
#: reads it rather than recomputing it, so the two stores agree by construction, not by luck.
_SESSIONS = """
        receipts AS (
            SELECT r.run_id, r.started_at, r.exit_code,
                   json_extract_string(e.extra, '$.session') AS session,
                   json_extract_string(e.extra, '$.class') AS class,
                   json_extract_string(e.extra, '$.gate_target') AS gate_target,
                   TRY_CAST(json_extract(e.extra, '$.scoped') AS BOOLEAN) AS scoped,
                   TRY_CAST(json_extract(e.extra, '$.kit_corroborated') AS BOOLEAN) AS guarded,
                   TRY_CAST(json_extract(e.extra, '$.bytes_out') AS BIGINT) AS bytes_out
            FROM runs r JOIN env_snapshots e USING (run_id)
            WHERE r.stage = 'receipt'),
        per_session AS (
            SELECT session,
                   count(*) AS commands,
                   bool_or(scoped) AS scoped,
                   bool_or(guarded) AS guarded
            FROM receipts GROUP BY session)
"""

REPORTS_ADOPTION: dict[str, ReportSpec] = {
    "receipt-adoption": ReportSpec(
        "Adoption (guarded runs, from the lake)",
        "The same fraction scripts/adoption.py prints from receipts.jsonl, from the lake: "
        "window, rows, sessions, guarded and scoped sessions, the denominator, unparsed.",
        f"""
        WITH {_SESSIONS},
        sources AS (
            SELECT coalesce(sum(rows), 0) AS rows_read,
                   coalesce(sum(unparsed), 0) AS unparsed,
                   min(first_ts) AS window_from, max(last_ts) AS window_to
            FROM receipt_sources)
        SELECT s.window_from, s.window_to,
               s.rows_read AS rows,
               coalesce((SELECT count(*) FROM receipts), 0) AS rows_stored,
               coalesce((SELECT count(*) FROM per_session), 0) AS sessions,
               coalesce((SELECT count(*) FROM per_session WHERE guarded), 0) AS guarded_sessions,
               coalesce((SELECT count(*) FROM per_session WHERE scoped), 0) AS scoped_sessions,
               (SELECT count(*) FROM per_session) AS denominator,
               s.unparsed,
               coalesce((SELECT count(*) FROM receipts WHERE bytes_out IS NOT NULL), 0)
                   AS bytes_measured,
               coalesce((SELECT string_agg(DISTINCT class, ', ' ORDER BY class) FROM receipts),
                        '—') AS classes
        FROM sources s
        """,  # noqa: S608 - in-package SQL fragment, values are bound
        (
            "window_from",
            "window_to",
            "rows",
            "rows_stored",
            "sessions",
            "guarded_sessions",
            "scoped_sessions",
            "denominator",
            "unparsed",
            "bytes_measured",
            "classes",
        ),
    ),
}
