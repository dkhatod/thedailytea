"""Time to cause (MTTC): a test file's first red, and the run that attributed it.

Every other report answers "is this change safe" or "what will it cost". This one answers the
claim the harness is actually making to its reader — *did any of this make anyone faster* — by
timing one red from the run that first showed it to the run that closed it:

- ``t_red`` — the first run where that test file has a failing result.
- ``t_cause`` — the first later run that **closed** it: the file is green there, or the failure
  is explicitly attributed as pre-existing (``red_attributions``, written by
  ``observe attribute``). Closing is not "the file stopped appearing": a red that nobody
  resolved is counted in its own column and never folded into a median.

Two rules decide what counts, and both are stated on the page itself because a reader will
otherwise assume the naive version:

- **A run that never executed the file is not evidence.** It can neither open an episode nor
  close one, so the run count beside every duration counts only the runs that executed that
  file. A ``not_run`` row (the module never started) is not a green run.
- **A narrow measurement may never close a wide one.** A red closes only in a run that observed
  the file at least as widely as the widest observation of it the lake holds. Tonight's lake
  shows why: ``src/lib/paper/types.test.ts`` is executed with 2 tests by the ``fe-smoke`` lane
  and with 194 by ``fe-scale``, so "any later run without a failure" would close a full-run red
  with a two-test smoke run that never ran the failing test.

The number is reported two ways that never merge: wall clock (``median_minutes`` /
``worst_minutes``, which moves with the machine) and ``runs_to_cause`` (which does not). Both
are per week and per file, plus an ``all`` row that is the total, so the one number a reader
remembers and the rows explaining it are the same page.

Three states, never two: a median that means something, ``UNKNOWN — insufficient history``
naming both floors (``MIN_RUNS``, ``MIN_EPISODES``), and a broken lake. ``0`` is never an
answer — an unresolved red has no duration at all and prints blank.
"""

from __future__ import annotations

from ._shared import TEST_RUNS
from ._spec import ReportSpec

__all__ = [
    "ATTRIBUTIONS_LIVE",
    "ATTRIBUTIONS_NONE",
    "COLUMNS",
    "DESCRIPTION",
    "MIN_EPISODES",
    "MIN_RUNS",
    "REPORTS_ATTRIBUTION",
    "REPORT_NAME",
    "TITLE",
    "file_key",
    "sql",
]

REPORT_NAME = "mttc"

#: Floors that decide "insufficient history" (reviewed constants, not parameters): an episode spans
#: at least two runs, so ten runs keeps one long episode from eating the window; below five
#: closed episodes a "median" is one file's bad day.
MIN_RUNS = 10
MIN_EPISODES = 5

TITLE = "Time to cause (MTTC): a test file's first red, and the run that attributed it"

#: One catalogue row (`report --list` skims these; the rules live in this docstring and, on a
#: page, in mttc.py's footer sentence): the two counts a reader acts on.
DESCRIPTION = (
    "Per week and per file: median and worst time-to-cause, the red episodes, and how many "
    "closed green, closed as attributed pre-existing, or were never closed at all."
)

#: The two rules that decide what counts, in the words the page uses. They live here because
#: the catalogue description cannot hold them (200-char bound) and a reader who does not know
#: them will assume the naive version: any later green closes any earlier red.
RULES = (
    "Unit rule: a run that never executed the file is not evidence — it can neither open nor "
    "close an episode, so runs_to_cause counts only the runs that executed that file. And a "
    "narrow measurement may never close a wide one: a red closes only in a run that observed "
    "the file at least as widely as the widest observation of it in this lake."
)

#: The query's one variable: the live attribution table, or an empty stand-in of the same shape
#: for a lake that predates it (``ensure_schema`` runs only on writable connects, by design, so
#: a read-only lake cannot be migrated). One builder produces both, so there is no second copy
#: of the query to drift.
ATTRIBUTIONS_LIVE = "attributions AS (SELECT run_id, file, code FROM red_attributions)"

ATTRIBUTIONS_NONE = (
    "attributions AS (SELECT CAST(NULL AS VARCHAR) AS run_id,"
    " CAST(NULL AS VARCHAR) AS file, CAST(NULL AS VARCHAR) AS code WHERE false)"
)

COLUMNS = (
    "scope",
    "week",
    "file",
    "reds",
    "closed_green",
    "pre_existing",
    "never_attributed",
    "median_minutes",
    "worst_minutes",
    "median_runs",
    "worst_runs",
    "runs_in_lake",
)


def file_key(alias: str) -> str:
    """The one answer to "which test file does this result belong to".

    ``test_results.file`` is the file for every current producer (vitest carries the test file
    there, pytest the test module), but a row can carry it only inside the nodeid, and a row
    with neither is named rather than dropped. The writer that records an attribution
    (``mttc.record_attribution``) validates through this same expression, so the report and the
    command can never disagree about which file a red belongs to.
    """
    return f"coalesce(nullif({alias}.file, ''), split_part({alias}.nodeid, '::', 1), '<unknown>')"


def sql(attributions: str = ATTRIBUTIONS_LIVE) -> str:
    """The one query: episodes, then the ``all`` / ``week`` / ``file`` rollup of them.

    ``attributions`` is the only variable (see ``ATTRIBUTIONS_LIVE`` / ``ATTRIBUTIONS_NONE``);
    everything else is the definition, so a reader can reproduce any cell with
    ``observe sql``.
    """
    key = file_key("tr")
    return f"""
        WITH runs_ordered AS (
            SELECT run_id, CAST(started_at AS TIMESTAMP) AS started_at,
                   row_number() OVER (ORDER BY CAST(started_at AS TIMESTAMP), run_id) AS run_n
            FROM runs WHERE {TEST_RUNS}),
        results AS (
            SELECT {key} AS file, tr.run_id, lower(coalesce(tr.outcome, '')) AS outcome
            FROM test_results tr),
        {attributions},
        decided AS (
            SELECT res.file, ro.run_id, ro.started_at, ro.run_n,
                   count(*) FILTER (WHERE res.outcome IN
                                    ('passed', 'pass', 'failed', 'fail', 'error')) AS decided_n,
                   count(*) FILTER (WHERE res.outcome IN ('failed', 'fail', 'error')) AS red_n,
                   -- Every failing row of this run carries an attribution. One unattributed
                   -- red in the same file/run keeps the episode ours.
                   coalesce(bool_and(a.code IS NOT NULL) FILTER (
                       WHERE res.outcome IN ('failed', 'fail', 'error')), false) AS attributed
            FROM results res
            JOIN runs_ordered ro USING (run_id)
            LEFT JOIN attributions a ON a.run_id = res.run_id AND a.file = res.file
            GROUP BY 1, 2, 3, 4
            -- The unit rule: a run that executed nothing here is not an observation.
            HAVING count(*) FILTER (WHERE res.outcome IN
                                    ('passed', 'pass', 'failed', 'fail', 'error')) > 0),
        obs AS (
            SELECT *, row_number() OVER (PARTITION BY file ORDER BY started_at, run_n) AS obs_n,
                   -- The bar a green run must clear to close a red in this file.
                   max(decided_n) OVER (PARTITION BY file) AS file_width_n
            FROM decided),
        flags AS (
            SELECT *,
                   red_n > 0 AND NOT attributed AS red_unresolved,
                   attributed OR (red_n = 0 AND decided_n >= file_width_n) AS close_ok
            FROM obs),
        state AS (
            SELECT *,
                   max(CASE WHEN red_unresolved THEN obs_n END) OVER w AS open_n,
                   max(CASE WHEN close_ok THEN obs_n END) OVER w AS close_n
            FROM flags
            WINDOW w AS (PARTITION BY file ORDER BY obs_n
                         ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)),
        -- In flight from the latest open to the latest close: no recursion, one comparison.
        marked AS (
            SELECT *, open_n IS NOT NULL AND (close_n IS NULL OR open_n > close_n) AS in_episode
            FROM state),
        prevs AS (
            SELECT *, lag(in_episode) OVER (PARTITION BY file ORDER BY obs_n) AS was_in_episode
            FROM marked),
        episodes AS (
            SELECT *,
                   sum(CASE WHEN in_episode AND NOT coalesce(was_in_episode, false)
                            THEN 1 ELSE 0 END) OVER (PARTITION BY file ORDER BY obs_n) AS ep
            FROM prevs),
        per_episode AS (
            SELECT file, ep, min(started_at) AS red_at, min(obs_n) AS first_n, max(obs_n) AS last_n
            FROM episodes WHERE in_episode GROUP BY 1, 2),
        -- The observation after an episode is, by construction, a close_ok one.
        closed AS (
            SELECT e.*, o.started_at AS cause_at, o.obs_n AS cause_n, o.red_n AS cause_red_n
            FROM per_episode e
            LEFT JOIN episodes o ON o.file = e.file AND o.obs_n = e.last_n + 1),
        timed AS (
            SELECT file,
                   CASE WHEN cause_n IS NULL THEN 'never'
                        WHEN cause_red_n > 0 THEN 'pre_existing' ELSE 'green' END AS state,
                   CAST(date_trunc('week', CAST(red_at AS TIMESTAMP)) AS DATE) AS week,
                   CASE WHEN cause_n IS NULL THEN NULL ELSE round(
                       date_diff('second', CAST(red_at AS TIMESTAMP),
                                 CAST(cause_at AS TIMESTAMP)) / 60.0, 1) END AS minutes,
                   CASE WHEN cause_n IS NULL THEN NULL
                        ELSE cause_n - first_n + 1 END AS runs_to_cause
            FROM closed)
        SELECT CASE WHEN GROUPING(week) = 1 AND GROUPING(file) = 1 THEN 'all'
                    WHEN GROUPING(file) = 1 THEN 'week' ELSE 'file' END AS scope,
               CASE WHEN GROUPING(week) = 1 THEN NULL ELSE week END AS week,
               CASE WHEN GROUPING(file) = 1 THEN NULL ELSE file END AS file,
               count(*) AS reds,
               count(*) FILTER (WHERE state = 'green') AS closed_green,
               count(*) FILTER (WHERE state = 'pre_existing') AS pre_existing,
               count(*) FILTER (WHERE state = 'never') AS never_attributed,
               round(median(minutes), 1) AS median_minutes,
               round(max(minutes), 1) AS worst_minutes,
               median(runs_to_cause) AS median_runs,
               max(runs_to_cause) AS worst_runs,
               -- Only on the total row: how many runs this page is drawn from, so the page
               -- states its own evidence instead of a reader guessing or passing it in.
               CASE WHEN GROUPING(week) = 1 AND GROUPING(file) = 1
                    THEN (SELECT count(*) FROM runs WHERE {TEST_RUNS}) END AS runs_in_lake
        FROM timed
        GROUP BY GROUPING SETS ((week, file), (week), ())
        ORDER BY CASE scope WHEN 'all' THEN 0 WHEN 'week' THEN 1 ELSE 2 END,
                 worst_minutes DESC NULLS LAST, week, file
        LIMIT $limit
    """  # noqa: S608 - in-package SQL fragment, values are bound


REPORTS_ATTRIBUTION: dict[str, ReportSpec] = {
    REPORT_NAME: ReportSpec(TITLE, DESCRIPTION, sql(), COLUMNS),
}
