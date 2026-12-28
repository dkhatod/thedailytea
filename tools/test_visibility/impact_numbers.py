"""The numbers that qualify a selection: how much of the impact graph is
built, and how often a recorded selection was wrong.

Measured 15 Dec: 228 coverage rows over 17 distinct source files and 75
nodeids, against 1 241 recordable source files and 744 test files the lake
has seen -- 1.4 % of the graph. A selection drawn from one hop of a 1.4 %
graph is not a verdict about the change; it is a sample, and a reader who
cannot see the sample size will read it as the verdict. So both numbers are
printed beside every selection (`observe affected`), not only in a report:
the graph's build, and the escape rate with the denominator it came from.

**What counts, and who owns each rule.** *Recordable* is the coverage
collector's own notion of where it records lines
(``coverage_collect._SOURCE_PREFIXES``: `backend/app/` for pytest,
`frontend/src/` for vitest) with the frontend suffixes **this module** owns
(`FRONTEND_SUFFIXES`) -- a `.css` file has no recorded lines, so counting it
would make the graph look smaller than it is. No collector-side suffix rule
exists: the collector records whatever a coverage report names, so this set is
the one home for "a frontend file with attributions". *With edges* and
*nodeids* come from the lake's ``test_coverage``; *manifest tests* is the
distinct test files the lake has observed, which is the test universe this
graph is scored against. The escape rate is `escape_scoring.compute_escapes` (also
re-exported as `selector.compute_escapes`) per recorded selection, summed here: one
scorer, one denominator, one line.

Nothing here writes unless asked, and every query fails soft: a lake
predating a table must print a smaller number, never crash a selection.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .coverage_collect import _SOURCE_PREFIXES
from .escape_scoring import compute_escapes
from .escape_totals import escape_totals
from .selector_common import _rows

#: Frontend files a vitest coverage run can attribute lines to. This module
#: defines the set -- the collector has no suffix rule of its own, it records
#: what a report names -- so this is its only home.
FRONTEND_SUFFIXES = {".ts", ".tsx", ".js", ".svelte"}

#: Selections scored per report. The escape rate is a rate over the recent
#: gates, not over every selection the lake ever recorded: bounding the scan
#: keeps the line cheap to print on every run, and the printed denominator
#: says how many it actually scored.
ESCAPE_SCAN_LIMIT = 20


def recordable_files(root: str | Path) -> list[str]:
    """Source files a coverage run could record lines for, repo-relative.

    One rule, the collector's: python under ``backend/app/`` in full, and the
    frontend sources whose lines a vitest report actually names.
    """
    base = Path(root)
    found: list[str] = []
    for prefix in _SOURCE_PREFIXES:
        directory = base / prefix
        if not directory.is_dir():
            continue
        for path in directory.rglob("*"):
            if not path.is_file():
                continue
            if prefix.startswith("frontend/"):
                if path.suffix not in FRONTEND_SUFFIXES:
                    continue
            elif path.suffix != ".py":
                continue
            found.append(path.relative_to(base).as_posix())
    return sorted(found)


def _count(conn: Any, sql: str) -> int:
    """Fail-soft scalar: a lake without the table counts as zero, not a crash."""
    try:
        row = conn.execute(sql).fetchone()
    except Exception:
        return 0
    return int(row[0] or 0) if row else 0


def graph_size(conn: Any, root: str | Path) -> dict[str, Any]:
    """The graph's build, from the lake plus the files the collectors could see."""
    recordable = len(recordable_files(root))
    sources = _count(conn, "SELECT COUNT(DISTINCT source_file) FROM test_coverage")
    return {
        "rows": _count(conn, "SELECT COUNT(*) FROM test_coverage"),
        "sources_with_edges": sources,
        "nodeids_with_coverage": _count(conn, "SELECT COUNT(DISTINCT nodeid) FROM test_coverage"),
        "recordable": recordable,
        "manifest_tests": _count(
            conn, "SELECT COUNT(DISTINCT file) FROM test_results WHERE file IS NOT NULL"
        ),
        "percent": (100.0 * sources / recordable) if recordable else 0.0,
    }


def graph_line(size: dict[str, Any]) -> str:
    """The printed line. Percent to one decimal: 1.4 %, never a bare '1 %'."""
    return (
        f"graph: {size['sources_with_edges']} source file(s) with edges of"
        f" {size['recordable']} recordable ({size['percent']:.1f} %)"
        f" · {size['nodeids_with_coverage']} nodeid(s) of"
        f" {size['manifest_tests']} manifest tests"
    )


def escape_scores(
    conn: Any, *, limit: int = ESCAPE_SCAN_LIMIT, persist: bool = False
) -> list[dict]:
    """The last ``limit`` shadow and gate selections, each scored by ``compute_escapes``.

    One scorer, two selection policies: nodeid-level shadow rows
    (``coverage``/``fallback``/``all``) and file-level ``verify-changed:*`` gate rows are
    both scored, each policy bounded to its own ``limit`` so a stream of gate rows cannot
    starve shadow rows out of the window.
    """
    queries = (
        "SELECT run_id FROM selection_runs"
        " WHERE mode IN ('coverage', 'fallback', 'all')"
        " ORDER BY (created_at IS NULL), created_at DESC, run_id DESC LIMIT ?",
        "SELECT run_id FROM selection_runs"
        " WHERE mode LIKE 'verify-changed:%'"
        " ORDER BY (created_at IS NULL), created_at DESC, run_id DESC LIMIT ?",
    )
    run_ids: list[str] = []
    for sql in queries:
        run_ids.extend(str(row[0]) for row in _rows(conn, sql, [limit]))
    return [compute_escapes(conn, run_id, persist=persist) for run_id in run_ids]


def escape_report(conn: Any, *, limit: int = ESCAPE_SCAN_LIMIT, persist: bool = False) -> dict:
    """Score the most recent recorded selections against the truth run at their sha.

    A selection is *judged* only when a clean full ``land-suite`` truth run measured its sha
    and that run carried at least one failure (``failures_total > 0``): a green truth run is
    joined but recall stays UNPROVEN, never a clean zero. ``pairs`` is the not-selected failure
    pairs (escaped + excused + pre-existing); ``selected_in_run`` / ``selected_passed`` are
    the over-selection. ``by_policy`` splits the same totals into nodeid shadow and file
    gate rows. ``persist`` writes each recall-judged score back onto its selection row.
    """
    return report_totals(escape_scores(conn, limit=limit, persist=persist))


def report_totals(scores: list[dict]) -> dict:
    """Totals plus the nodeid shadow / file gate policy split of the same scores."""
    report = escape_totals(scores)
    report["by_policy"] = {
        policy: escape_totals([one for one in scores if one.get("policy") == policy])
        for policy in ("nodeid", "file")
    }
    return report


def escape_line(report: dict) -> str:
    """One printed line with honest states, never a bare ``0 %`` or a vacuous pass.

    * ``NOT MEASURED`` -- no recorded selection with a truth run at its sha.
    * ``NOT PROVEN`` -- a truth run is joined but has zero failures, so recall has no
      failing case to catch and ``escaped=0`` proves nothing.
    * ``judged`` -- the truth run carried failures and every one was inside the selection
      (zero escapes) or escaped K of N not-selected pairs, with ``failures_total`` beside it.
    """
    if not report["selections"]:
        return (
            "escapes: NOT MEASURED (n=0 selections judged) — no recorded selection;"
            " record one (`observe affected --record`) and run a truth run at its sha"
        )
    if not report["joined"]:
        return (
            f"escapes: NOT MEASURED (n=0 selections judged of {report['selections']} recorded)"
            " — no truth run at a recorded selection's sha (`git_snapshots.sha == head_sha`,"
            " dirty=false)"
        )
    over = f"over-selection {report['selected_passed']}/{report['selected_in_run']}"
    if not report["judged"]:
        return (
            f"escapes: NOT PROVEN — {report['unproven']} truth run(s) had 0 failures"
            " (recall needs a failing case; escaped=0 is vacuous) ·"
            f" {report['joined']} joined · {over}"
        )
    tail = (
        f" · {report['judged']} selection(s) judged"
        f" · failures_total={report['failures_total']} · {over}"
    )
    if report["pairs"]:
        head = (
            f"escapes: {report['escaped']}/{report['pairs']} not-selected failure pairs"
            f" ({100 * report['rate']:.1f} %) · excused {report['excused']}"
            f" · pre-existing {report['pre_existing']}"
        )
    else:
        head = "escapes: judged — 0 not-selected failure pairs"
    if report.get("unproven"):
        tail += f" · {report['unproven']} unproven truth run(s) with 0 failures"
    return head + tail
