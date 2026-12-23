"""MTTC as a verdict: the page, its exit code, and the one fact that makes it meaningful.

``reports_sql/attribution.py`` holds the definition (and the SQL). This module holds what a SQL
spec cannot say: **which of the three states the number is in**, and the writer for its second
input, the attribution of a red.

Three states, and the codes exist so a caller cannot confuse them:

===  ==========================================================================
0    a measured report (``runs >= MIN_RUNS`` and ``resolved episodes >= MIN_EPISODES``)
3    ``UNKNOWN — insufficient history``; the page still prints, medians blank
2    measured nothing: no lake file, or a lake holding no run
1    a broken lake: the file exists and the query raised
===  ==========================================================================

``2`` rather than ``3`` for an empty lake is not a preference: ``test_visibility_honesty``
drives every ``COMMANDS`` entry bare against a missing and an empty lake and accepts only
"0 with a ``_Source:`` line" or "2 with a message", so an unmeasured run of a command is
never allowed to look like a verdict. ``make mttc`` cannot carry ``3`` at all — make returns
``2`` for any failing recipe — so its recipe prints this tool's own code on the last line.

The verdict text is ``verdict_line``, which ``reports.py`` also calls as the takeaway override,
so ``observe report mttc`` and ``observe mttc`` cannot disagree about what the same lake means.
"""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, NamedTuple

from . import lake, reports
from .reports_sql._catalogue import EMPTY_NOTES
from .reports_sql.attribution import (
    ATTRIBUTIONS_LIVE,
    ATTRIBUTIONS_NONE,
    DESCRIPTION,
    MIN_EPISODES,
    MIN_RUNS,
    REPORT_NAME,
    RULES,
    TITLE,
    file_key,
    sql,
)

__all__ = [
    "ATTRIBUTION_USAGE",
    "Page",
    "attribute",
    "main",
    "page",
    "record_attribution",
    "verdict_line",
]

#: Rows one page shows: the total, the weeks, then the worst files — equal to the renderer's own
#: cap, so the footer's "at most 200 rows shown" is the truth and not an overstatement.
LIMIT = 200

#: The only attribution code today. The column exists so a second one is data, not a migration.
PRE_EXISTING = "pre_existing"

ATTRIBUTION_USAGE = (
    "usage: observe attribute <run-id> <file>\n"
    "       Records that this run's failures in <file> predate the change, so `observe report\n"
    "       mttc` can close the red as pre-existing instead of counting it as never resolved.\n"
    "       <file> is the key `observe report mttc` prints"
    "       (e.g. tools/test_visibility/tests/test_x.py)."
)


class Page(NamedTuple):
    """One rendered page plus the verdict it carries."""

    markdown: str
    code: int
    headers: list[str]
    rows: list[tuple[Any, ...]]
    summary: dict[str, Any]  # the scope='all' row by column name; {} when nothing was measured
    note: str  # the footer's own sentence (pace, missing attribution table)


# --- reading -------------------------------------------------------------------------


def _summary(headers: list[str], rows: list[tuple[Any, ...]]) -> dict[str, Any]:
    """The ``scope = 'all'`` row as a dict, or ``{}`` when the page has no total row."""
    for row in rows:
        cells = dict(zip(headers, row, strict=False))
        if cells.get("scope") == "all":
            return cells
    return {}


def resolved_episodes(summary: dict[str, Any]) -> int:
    """Reds that were closed — green or attributed. An unresolved red is not a resolution."""
    return int(summary.get("closed_green") or 0) + int(summary.get("pre_existing") or 0)


def _plural(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def _floor_line(summary: dict[str, Any]) -> str:
    """Why this lake cannot answer yet, naming both floors and what it holds instead."""
    runs = int(summary.get("runs_in_lake") or 0)
    resolved = resolved_episodes(summary)
    return (
        f"MTTC UNKNOWN — insufficient history: {_plural(runs, 'run')}, "
        f"{_plural(resolved, 'resolved episode')}. A median needs {MIN_EPISODES} resolved "
        f"episodes over {MIN_RUNS} runs; this lake has "
        f"{_plural(int(summary.get('reds') or 0), 'red')}, "
        f"{int(summary.get('never_attributed') or 0)} never attributed."
    )


def _minutes(value: Any) -> str:
    return "unknown" if value is None else f"{float(value):g} min"


def _runs(value: Any) -> str:
    return "unknown" if value is None else f"{float(value):g} run(s)"


def verdict_line(headers: list[str], rows: list[tuple[Any, ...]]) -> str:
    """The one line a skimmer reads. Shared by ``observe mttc`` and ``observe report mttc``."""
    summary = _summary(list(headers), rows)
    if not summary:
        return f"**Takeaway:** {EMPTY_NOTES[REPORT_NAME]}"
    if int(summary.get("runs_in_lake") or 0) < MIN_RUNS or (
        resolved_episodes(summary) < MIN_EPISODES
    ):
        return f"**Takeaway:** {_floor_line(summary)}"
    return (
        f"**Takeaway:** median time to cause {_minutes(summary.get('median_minutes'))}"
        f" over {_plural(resolved_episodes(summary), 'resolved episode')}"
        f" ({_runs(summary.get('median_runs'))}), worst "
        f"{_minutes(summary.get('worst_minutes'))} ({_runs(summary.get('worst_runs'))}); "
        f"{_plural(int(summary.get('never_attributed') or 0), 'red')} never attributed, "
        f"{int(summary.get('pre_existing') or 0)} attributed pre-existing."
    )


def _attribution_source(conn: Any) -> str:
    """The live table, or an empty stand-in when the lake predates it.

    A read-only lake is never migrated (``ensure_schema`` runs on writable connects only), so
    after this report ships the column may not exist yet. That must read as "nothing has been
    attributed", never as a broken lake.
    """
    row = conn.execute(
        "SELECT count(*) FROM duckdb_tables() WHERE table_name = 'red_attributions'"
    ).fetchone()
    return ATTRIBUTIONS_LIVE if row and row[0] else ATTRIBUTIONS_NONE


def _lake_span(conn: Any) -> tuple[int, float | None, datetime | None]:
    """(runs, span in days, last started_at): the pace a projection is allowed to use."""
    row = conn.execute("SELECT count(*), min(started_at), max(started_at) FROM runs").fetchone()
    runs = int(row[0] or 0)
    if not runs or row[1] is None or row[2] is None:
        return runs, None, None
    days = (row[2] - row[1]).total_seconds() / 86400.0
    return runs, (days if days > 0 else None), row[2]


def _pace_line(runs: int, span_days: float | None, last: datetime | None) -> str:
    """How far away the run floor is, from the lake's own pace — or that no pace exists."""
    left = MIN_RUNS - runs
    if span_days is None or last is None:
        return (
            f"{left} more run(s) needed, and no pace is measured yet (one run, or every run at "
            "the same instant), so there is no date to give."
        )
    pace = runs / span_days
    when = last + timedelta(days=left / pace)
    return (
        f"{left} more run(s) at the observed {pace:.1f} runs/day ⇒ ~{when:%Y-%m-%d %H:%M} from "
        "the lake's last run. Resolved episodes do not follow from run count: a red has to be "
        "closed by a run that shows the file green."
    )


def _note(
    summary: dict[str, Any], span_days: float | None, last: datetime | None, absent: bool
) -> str:
    parts = [
        RULES,
        "Durations are wall clock between runs and move with the machine; the run count beside "
        "them does not. An unresolved red has no duration and is never in a median.",
    ]
    runs = int(summary.get("runs_in_lake") or 0)
    if runs < MIN_RUNS:
        parts.append(_pace_line(runs, span_days, last))
    if absent:
        parts.append(
            "attribution table absent: nothing has ever been attributed in this lake — the next "
            "observed run or `observe ingest` adds it, and `observe attribute` fills it."
        )
    return " ".join(parts)


def _page_text(
    target: Path,
    headers: list[str],
    rows: list[tuple[Any, ...]],
    note: str,
) -> str:
    return reports._render(
        TITLE,
        DESCRIPTION,
        headers,
        rows,
        empty_note=EMPTY_NOTES.get(REPORT_NAME),
        report_name=REPORT_NAME,
        footer_note=note or None,
        source=reports._lake_label(str(target)),
    )


def page(conn: Any = None, path: Path | None = None) -> Page:
    """Render MTTC and decide its state. Never raises for a missing, empty or broken lake."""
    target = Path(path) if path is not None else Path(lake.lake_path())
    owned = conn is None
    if owned:
        if not target.is_file():
            text = (
                f"# {TITLE}\n\n"
                f"**Takeaway:** MTTC UNKNOWN — measured nothing: no lake at {target}.\n\n"
                "Nothing has been observed yet, so there is no red to time. This is a "
                "measurement of nothing, never a zero time to cause.\n"
            )
            return Page(text, 2, [], [], {}, f"no lake at {target}")
        conn = lake.connect(read_only=True)
    try:
        source = _attribution_source(conn)
        absent = source == ATTRIBUTIONS_NONE
        try:
            cursor = conn.execute(sql(source), {"limit": LIMIT})
            headers = [str(column[0]) for column in (cursor.description or ())]
            rows = [tuple(row) for row in cursor.fetchall()]
            _, span_days, last = _lake_span(conn)
        except Exception as exc:  # a lake that exists and cannot answer is broken, not empty
            detail = f"{type(exc).__name__}: {exc}"[:200]
            text = (
                f"# {TITLE}\n\n"
                f"**Takeaway:** MTTC BROKEN LAKE — the lake at {target} could not answer: "
                f"{reports._fmt_cell(detail)}.\n\n"
                "A broken lake is not a fast one and not a clean one. Fix the lake (or the "
                "report's SQL) and retry.\n"
            )
            return Page(text, 1, [], [], {}, detail)
    finally:
        if owned:
            conn.close()
    summary = _summary(headers, rows)
    runs = int(summary.get("runs_in_lake") or 0) if summary else 0
    if runs == 0:
        text = (
            f"# {TITLE}\n\n"
            f"**Takeaway:** MTTC UNKNOWN — measured nothing: the lake at {target} holds 0 runs.\n\n"
            f"_{EMPTY_NOTES[REPORT_NAME]}_\n\n"
            f"_Source: {reports._lake_label(str(target))} (read-only)._\n"
        )
        return Page(text, 2, headers, rows, {}, f"the lake at {target} holds 0 runs")
    note = _note(summary, span_days, last, absent)
    code = 3 if (runs < MIN_RUNS or resolved_episodes(summary) < MIN_EPISODES) else 0
    return Page(_page_text(target, headers, rows, note), code, headers, rows, summary, note)


def main(argv: list[str] | None = None) -> int:
    """``observe mttc`` — the page on stdout, the state as the exit code, reasons on stderr."""
    args = list(argv or [])
    if args and args[0] in ("-h", "--help"):
        print(ATTRIBUTION_USAGE, file=sys.stderr)
        return 2
    result = page()
    sys.stdout.write(result.markdown)
    sys.stdout.flush()  # the reason below is stderr: keep it after the page, not before it
    if result.code == 3:
        print(f"observer error: {_floor_line(result.summary)}", file=sys.stderr)
    elif result.code:
        print(f"observer error: mttc exit {result.code} — {result.note}", file=sys.stderr)
    return result.code


# --- writing: the second input -------------------------------------------------------


def record_attribution(conn: Any, run_id: str, file: str, code: str = PRE_EXISTING) -> int:
    """Record that ``run_id``'s failures in ``file`` are not ours; returns results covered.

    INSERT-only and idempotent (primary key ``(run_id, file)``): ``test_results`` is never
    mutated, so a re-ingest of that run cannot lose the attribution. ``0`` means the run never
    executed that file — the caller must not report that as work.
    """
    # The fragment is this package's own "which file" expression; the values are bound.
    where = file_key("t")
    statement = f"SELECT count(*) FROM test_results t WHERE run_id = ? AND {where} = ?"  # noqa: S608
    matched = conn.execute(statement, [run_id, file]).fetchone()
    if not matched or not matched[0]:
        return 0
    conn.execute(
        "INSERT INTO red_attributions (run_id, file, code, noted_at) VALUES (?, ?, ?, ?)"
        " ON CONFLICT DO NOTHING",
        [run_id, file, code, datetime.now(UTC).replace(tzinfo=None)],
    )
    return int(matched[0])


def attribute(args: list[str]) -> int:
    """``observe attribute <run-id> <file>`` — a write that wrote nothing exits 2."""
    if len(args) != 2 or any(arg.startswith("-") for arg in args):
        print(ATTRIBUTION_USAGE, file=sys.stderr)
        return 2
    run_id, file = args
    target = Path(lake.lake_path())
    if not target.is_file():
        print(f"observer error: no lake at {target}; nothing to attribute.", file=sys.stderr)
        return 2
    conn = lake.connect()
    try:
        matched = record_attribution(conn, run_id, file)
    except Exception as exc:
        print(f"observer error: could not attribute {file} in {run_id}: {exc}", file=sys.stderr)
        return 2
    finally:
        conn.close()
    if not matched:
        print(
            f"observer error: {run_id} has no result for {file!r}; nothing was attributed."
            " Copy the file key from `observe report mttc`.",
            file=sys.stderr,
        )
        return 2
    print(f"attributed {file} in {run_id} → {PRE_EXISTING} ({matched} result(s)).")
    return 0
