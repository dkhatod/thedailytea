"""Escape scoring: one recorded selection against the truth run at its sha.

Split from ``selector.py`` when that file reached its recorded size budget; the
selection algorithm and this scorer are different responsibilities. Every rule
here is about attribution: a failure only counts against a selection when the
run that produced it measured the *same clean tree* (``git_snapshots.sha ==
selection_runs.head_sha`` and ``dirty = false``), and a not-selected failure is
excused (flaky / signature seen before the selection) or pre-existing (the
nodeid already failed at the selection's ``base_sha``) before it is an escape.
The over-selection counts (``selected_in_run`` / ``selected_passed``) are the
cost half read from the same truth run.
"""

from __future__ import annotations

from typing import Any

from .selector_common import (
    _FAIL_OUTCOMES,
    _PASS_OUTCOMES,
    _as_naive,
    _rows,
    is_flaky,
)

#: The stage the landing's truth run writes: `scripts/land_check.py::run_suite` runs the full
#: `scripts/tests` suite through `observe run land-suite -- ...`, so this stage is the full
#: universe at the landed sha. Another observed stage at the same sha (a partial fast run, e.g.
#: `ci-backend-fast`) is NOT a truth run: tests it never executed would read as "no escapes".
TRUTH_STAGE = "land-suite"


def _clean_runs_at(
    conn: Any, sha: str | None, *, with_tests: bool, stage: str | None = None
) -> list[str]:
    """Trusted observed runs whose clean git snapshot measured exactly ``sha``.

    A run at another sha, or on a dirty tree, is not a truth run for a
    selection recorded at ``sha``: its failures are not attributable to that
    tree. ``with_tests`` excludes receipt/crashed runs that measured no tests;
    ``stage`` names one stage (the landing's full `land-suite` truth run) and
    leaves the base-failure question open when ``None``.
    """
    if not sha:
        return []
    sql = (
        "SELECT r.run_id FROM runs r JOIN git_snapshots g ON g.run_id = r.run_id"
        " WHERE g.sha = ? AND g.dirty = false AND r.verdict IN ('green', 'red')"
    )
    params: list[Any] = [sha]
    if stage is not None:
        sql += " AND r.stage = ?"
        params.append(stage)
    if with_tests:
        sql += " AND EXISTS (SELECT 1 FROM test_results t WHERE t.run_id = r.run_id)"
    sql += " ORDER BY r.started_at DESC, r.run_id DESC"
    return [str(row[0]) for row in _rows(conn, sql, params)]


def compute_escapes(conn: Any, selection_run_id: str, *, persist: bool = True) -> dict[str, Any]:
    """Score a recorded selection against the truth run at its sha.

    A truth run is the landing's full `stage='land-suite'` observed run whose clean git snapshot
    is the selection's ``head_sha`` -- another sha's run, a dirty tree or another stage (a
    partial run at the same sha) never counts. A failure pair
    (nodeid, signature) in the truth run escapes unless its nodeid was selected,
    the nodeid was already failing at the ``base_sha`` (pre-existing), the nodeid
    is flaky on prior history, or the signature was seen before the selection.
    ``judged`` is False when no truth run exists at the selection's sha: zero
    not-selected pairs then mean "not measured", never "zero escapes".
    ``selected_in_run`` / ``selected_passed`` are the over-selection: selected
    nodeids the truth run contained, and how many of those passed. ``rate`` is
    escaped pairs over all not-selected failure pairs (the denominator includes
    excused and pre-existing pairs). ``persist`` writes the score back onto the
    selection row only when judged; an unjudged row stays NULL.
    """
    rows = _rows(
        conn,
        "SELECT pr, selected_nodeids, created_at, base_sha, head_sha FROM selection_runs"
        " WHERE run_id = ? ORDER BY created_at DESC",
        [selection_run_id],
    )
    if not rows:
        raise ValueError(f"unknown selection run: {selection_run_id}")
    pr, selected_raw, created_raw, base_sha, head_sha = rows[0]
    selected = {str(n) for n in (selected_raw or [])}
    created = _as_naive(created_raw)

    truth_ids = _clean_runs_at(conn, head_sha, with_tests=True, stage=TRUTH_STAGE)
    outcomes: dict[str, set[str]] = {}
    pairs: set[tuple[str, str]] = set()
    if truth_ids:
        marks = ", ".join("?" for _ in truth_ids)
        for nodeid, signature, outcome in _rows(
            conn,
            "SELECT t.nodeid, t.signature, lower(coalesce(t.outcome, ''))"  # noqa: S608 - marks='?, ?'
            " FROM test_results t JOIN runs r ON r.run_id = t.run_id"
            f" WHERE r.run_id IN ({marks})",
            truth_ids,
        ):
            node = str(nodeid)
            outcomes.setdefault(node, set()).add(str(outcome))
            if outcome in _FAIL_OUTCOMES:
                pairs.add((node, str(signature or "")))

    prior: dict[str, dict[str, Any]] = {}
    if created is not None:
        hist_sql = (
            "SELECT t.nodeid, lower(coalesce(t.outcome, '')), t.signature"
            " FROM test_results t JOIN runs r ON r.run_id = t.run_id"
            " WHERE r.started_at <= ?"
        )
        hist_params: list[Any] = [created]
        if truth_ids:
            # A truth run recorded before the selection row (CI records the
            # selection after the observed runs) is the evidence being scored,
            # never "history" that excuses its own failures.
            marks = ", ".join("?" for _ in truth_ids)
            hist_sql += f" AND r.run_id NOT IN ({marks})"
            hist_params += truth_ids
        for nodeid, outcome, signature in _rows(conn, hist_sql, hist_params):
            hist = prior.setdefault(str(nodeid), {"fails": 0, "passes": 0, "signatures": set()})
            if outcome in _FAIL_OUTCOMES:
                hist["fails"] += 1
                if signature:
                    hist["signatures"].add(str(signature))
            elif outcome in _PASS_OUTCOMES:
                hist["passes"] += 1

    base_failures: set[str] = set()
    base_ids = _clean_runs_at(conn, base_sha, with_tests=False)
    if base_ids:
        marks = ", ".join("?" for _ in base_ids)
        for (nodeid,) in _rows(
            conn,
            "SELECT DISTINCT t.nodeid FROM test_results t JOIN runs r ON r.run_id = t.run_id"  # noqa: S608 - marks='?, ?'
            f" WHERE r.run_id IN ({marks})"
            " AND lower(coalesce(t.outcome, '')) IN ('failed', 'fail', 'error')",
            base_ids,
        ):
            base_failures.add(str(nodeid))

    passed_outcomes = set(_PASS_OUTCOMES)
    selected_in_run = sum(1 for n in selected if n in outcomes)
    selected_passed = sum(1 for n in selected if outcomes.get(n) and outcomes[n] <= passed_outcomes)

    escaped_pairs: set[tuple[str, str]] = set()
    excused = 0
    pre_existing = 0
    in_selected = 0
    not_selected = 0
    for nodeid, signature in pairs:
        if nodeid in selected:
            in_selected += 1
            continue
        not_selected += 1
        hist = prior.get(nodeid, {})
        if nodeid in base_failures:
            pre_existing += 1
        elif is_flaky(hist) or (signature and signature in hist.get("signatures", set())):
            excused += 1
        else:
            escaped_pairs.add((nodeid, signature))
    escaped_nodeids = sorted({n for n, _s in escaped_pairs})
    escaped_signatures = sorted({s for _n, s in escaped_pairs if s})
    judged = bool(truth_ids)
    result: dict[str, Any] = {
        "run_id": selection_run_id,
        "pr": str(pr),
        "head_sha": head_sha,
        "judged": judged,
        "truth_runs": len(truth_ids),
        "escaped": len(escaped_pairs),
        "excused": excused,
        "pre_existing": pre_existing,
        "failures": not_selected,
        "failures_total": len(pairs),
        "failures_in_selected": in_selected,
        "selected_in_run": selected_in_run,
        "selected_passed": selected_passed,
        "rate": (len(escaped_pairs) / not_selected) if not_selected else 0.0,
        "escaped_nodeids": escaped_nodeids,
        "escaped_signatures": escaped_signatures,
    }
    if persist and judged:
        conn.execute(
            "UPDATE selection_runs SET escaped_nodeids = ?, escaped_signatures = ?"
            " WHERE run_id = ? AND pr = ?",
            [escaped_nodeids, escaped_signatures, selection_run_id, str(pr)],
        )
    return result
