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
graph is scored against. The escape rate is `selector.compute_escapes` per
recorded selection, summed here: one scorer, one denominator, one line.

Nothing here writes unless asked, and every query fails soft: a lake
predating a table must print a smaller number, never crash a selection.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .coverage_collect import _SOURCE_PREFIXES
from .selector import _rows, compute_escapes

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


def escape_report(conn: Any, *, limit: int = ESCAPE_SCAN_LIMIT, persist: bool = False) -> dict:
    """Score the most recent recorded selections against the runs after them.

    ``scored`` counts the selections a later failing run could judge at all --
    a selection with no later failure pair is not evidence either way -- so
    the printed rate always carries the denominator it came from. ``persist``
    writes each score back onto its selection row (the writable path, used by
    the selection command when it records); scoring in a read-only lake is the
    default because that is how the command opens it.
    """
    run_ids = [
        str(row[0])
        for row in _rows(
            conn,
            # The shadow selector's nodeid-level modes only: `verify-changed` logs file-level
            # selections (`verify-changed:*`), and scoring a file path against failing nodeids
            # would call every failure an escape.
            "SELECT run_id FROM selection_runs"
            " WHERE mode IN ('coverage', 'fallback', 'all')"
            " ORDER BY (created_at IS NULL), created_at DESC, run_id DESC LIMIT ?",
            [limit],
        )
    ]
    totals: dict[str, int | float] = {
        "selections": len(run_ids),
        "scored": 0,
        "pairs": 0,
        "escaped": 0,
        "excused": 0,
    }
    for run_id in run_ids:
        scored = compute_escapes(conn, run_id, persist=persist)
        totals["pairs"] += scored["failures"]
        totals["escaped"] += scored["escaped"]
        totals["excused"] += scored["excused"]
        totals["scored"] += 1 if scored["failures"] else 0
    totals["rate"] = (totals["escaped"] / totals["pairs"]) if totals["pairs"] else 0.0
    return totals


def escape_line(report: dict) -> str:
    """One printed line: ``NOT REPORTED`` rather than ``0 %`` when nothing was scored.

    A 0 % escape rate from zero scored selections is a lie with good manners;
    the line names the command that would produce a real one instead.
    """
    if not report["scored"]:
        return (
            "escapes: NOT REPORTED (n=0 selections scored) — needs a recorded selection"
            " (`observe affected --record`) and a later failing run in the lake"
        )
    return (
        f"escapes: {report['escaped']}/{report['pairs']} pairs"
        f" ({100 * report['rate']:.1f} %) · {report['scored']} selection(s) scored"
    )
