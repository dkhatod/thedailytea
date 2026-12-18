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
    """The last ``limit`` recorded shadow selections, each scored by ``compute_escapes``.

    One query, one scorer: ``escape_report`` sums these and ``scripts/escape_rate.py`` prints
    them per landing, so the set of selections scored and the rule that scores each cannot
    drift between the line and the page. The shadow selector's nodeid-level modes only:
    `verify-changed` logs file-level selections (`verify-changed:*`), and scoring a file path
    against failing nodeids would call every failure an escape.
    """
    run_ids = [
        str(row[0])
        for row in _rows(
            conn,
            "SELECT run_id FROM selection_runs"
            " WHERE mode IN ('coverage', 'fallback', 'all')"
            " ORDER BY (created_at IS NULL), created_at DESC, run_id DESC LIMIT ?",
            [limit],
        )
    ]
    return [compute_escapes(conn, run_id, persist=persist) for run_id in run_ids]


def escape_report(conn: Any, *, limit: int = ESCAPE_SCAN_LIMIT, persist: bool = False) -> dict:
    """Score the most recent recorded selections against the truth run at their sha.

    A selection is *judged* only when a trusted observed run measured the same
    clean tree (``git_snapshots.sha == selection_runs.head_sha``, ``dirty =
    false``, ``stage = 'land-suite'`` -- the landing's full truth run, see
    ``escape_scoring.TRUTH_STAGE``). ``judged`` is the rate's denominator: a selection with no
    truth run at its sha is not measured (zero judged, zero pairs), while a judged selection
    with no not-selected failure pair is zero escapes -- two different answers the old
    ``scored`` counter collapsed into NOT REPORTED. ``pairs`` is the not-selected failure pairs
    (escaped + excused + pre-existing); ``selected_in_run`` / ``selected_passed`` the
    over-selection. ``persist`` writes each judged score back onto its selection row; scoring
    in a read-only lake is the default because that is how the command opens it.
    """
    scores = escape_scores(conn, limit=limit, persist=persist)
    return escape_totals(scores)


def escape_totals(scores: list[dict]) -> dict:
    """Sum scored selections (``escape_scores``) into the report ``escape_line`` prints.

    Unjudged selections count in ``selections`` only: they are recorded but not measured, so
    they change no pair, no escape and no over-selection.
    """
    totals: dict[str, int | float] = {
        "selections": len(scores),
        "judged": 0,
        "pairs": 0,
        "escaped": 0,
        "excused": 0,
        "pre_existing": 0,
        "selected_in_run": 0,
        "selected_passed": 0,
    }
    for scored in scores:
        if not scored["judged"]:
            continue
        totals["judged"] += 1
        totals["pairs"] += scored["failures"]
        totals["escaped"] += scored["escaped"]
        totals["excused"] += scored["excused"]
        totals["pre_existing"] += scored["pre_existing"]
        totals["selected_in_run"] += scored["selected_in_run"]
        totals["selected_passed"] += scored["selected_passed"]
    totals["rate"] = (totals["escaped"] / totals["pairs"]) if totals["pairs"] else 0.0
    return totals


def escape_line(report: dict) -> str:
    """One printed line with three distinct states, never a bare ``0 %``.

    * ``NOT MEASURED`` -- no recorded selection, or none with a truth run at
      its sha: there is nothing to judge, so no rate exists.
    * ``judged — 0 not-selected failure pairs`` -- a truth run judged the
      selection and every failure it had was inside the selection: zero
      escapes, a fact rather than an absence.
    * ``pairs`` -- escaped K over the N not-selected failure pairs, with the
      excused/pre-existing split and the over-selection fraction.
    """
    if not report["judged"]:
        if not report["selections"]:
            return (
                "escapes: NOT MEASURED (n=0 selections judged) — no recorded selection;"
                " record one (`observe affected --record`) and run a truth run at its sha"
            )
        return (
            f"escapes: NOT MEASURED (n=0 selections judged of {report['selections']} recorded)"
            " — no truth run at a recorded selection's sha (`git_snapshots.sha == head_sha`,"
            " dirty=false)"
        )
    over = f"over-selection {report['selected_passed']}/{report['selected_in_run']}"
    if not report["pairs"]:
        return (
            "escapes: judged — 0 not-selected failure pairs ·"
            f" {report['judged']} selection(s) judged · {over}"
        )
    return (
        f"escapes: {report['escaped']}/{report['pairs']} not-selected failure pairs"
        f" ({100 * report['rate']:.1f} %) · excused {report['excused']}"
        f" · pre-existing {report['pre_existing']}"
        f" · {report['judged']} selection(s) judged · {over}"
    )
