"""Escape scoring: one recorded selection against the truth run at its sha.

Split from ``selector.py`` when that file reached its recorded size budget; the
selection algorithm and this scorer are different responsibilities. Every rule
here is about attribution: a failure only counts against a selection when the
run that produced it measured the *same clean tree* (``git_snapshots.sha ==
selection_runs.head_sha`` and ``dirty = false``), and a not-selected failure is
excused (flaky / signature seen before the selection) or pre-existing only when a
clean base run is observed at a ``base_sha != head_sha``; a refused or unknown base
cannot excuse failures, and ``base_excusal`` records which case applied.
The over-selection counts (``selected_in_run`` / ``selected_passed``) are the
cost half read from the same truth run. Only the landing's full truth run is the
universe: a partial fast run at the same sha is not a truth run, because tests it
never executed would read as "no escapes".

Recall is judged only when the truth run carries at least one failure
(``failures_total > 0``): a green run proves the selection did not miss a
failure only vacuously and stays UNPROVEN. Both selection policies are scored:
nodeid rows (``coverage``/``fallback``/``all``) match exact nodeids or a
parametrized base nodeid against the observed variants, and file-level
``verify-changed:*`` gate rows match selected test files against truth nodeids.
"""

from __future__ import annotations

from typing import Any

from .escape_history import load_prior, load_truth
from .escape_policy import FILE_POLICY_PREFIX, selection_matcher, selection_metrics
from .escape_runs import clean_runs_at
from .selector_common import _PASS_OUTCOMES, _as_naive, _rows, is_flaky

# why: a partial run at the same sha would read unexecuted tests as "no escapes" · escape_scoring.py
TRUTH_STAGE = "land-suite"


def compute_escapes(conn: Any, selection_run_id: str, *, persist: bool = True) -> dict[str, Any]:
    """Score a recorded selection against the truth run at its sha.

    A truth run is the landing's full `stage='land-suite'` observed run whose clean git snapshot
    is the selection's ``head_sha`` -- another sha's run, a dirty tree or another stage (a
    partial run at the same sha) never counts. A failure pair
    (nodeid, signature) in the truth run escapes unless its nodeid was selected,
    the nodeid was already failing at the ``base_sha`` (pre-existing, only when a
    clean base run is observed at a ``base_sha != head_sha``; the truth run is never
    its own base), the nodeid is flaky on prior history, or the signature was seen
    before the selection. ``base_excusal`` records ``applied``,
    ``refused_base_equals_head``, ``unknown_missing_base_sha`` or
    ``unknown_no_base_run``; ``base_sha``, ``mode`` and ``selected`` identify the
    selection scored. ``truth_joined`` says a clean truth run exists; ``judged``
    (and ``recall_judgeable``) is True only when it also has failures_total > 0,
    so a green truth run is joined but UNPROVEN and its escaped=0 is vacuous.
    ``selected_in_run`` / ``selected_passed`` are the over-selection: truth
    nodeids the selection covered (a parametrized base covers its variants) and
    how many passed. ``universe_size`` / ``selected_fraction`` /
    ``covered_fraction`` / ``mode_consistent`` report the truth universe and
    whether a recorded mode=all label matches it. ``rate`` is escaped pairs over
    all not-selected failure pairs. ``persist`` writes the score back onto the
    selection row only when judged; an unjudged row stays NULL.
    """
    rows = _rows(
        conn,
        "SELECT pr, selected_nodeids, created_at, base_sha, head_sha, mode"
        " FROM selection_runs WHERE run_id = ? ORDER BY created_at DESC",
        [selection_run_id],
    )
    if not rows:
        raise ValueError(f"unknown selection run: {selection_run_id}")
    pr, selected_raw, created_raw, base_sha, head_sha, mode = rows[0]
    mode_text = str(mode or "")
    selected = {str(n) for n in (selected_raw or [])}
    is_selected = selection_matcher(mode_text, selected)
    created = _as_naive(created_raw)

    truth_ids, outcomes, pairs = load_truth(conn, head_sha, TRUTH_STAGE)
    prior = load_prior(conn, truth_ids, created)

    base_failures: set[str] = set()
    if not base_sha:
        base_excusal, base_runs = "unknown_missing_base_sha", 0
    elif base_sha == head_sha:
        base_excusal, base_runs = "refused_base_equals_head", 0
    else:
        truth_skip = set(truth_ids)
        base_ids = [
            run_id
            for run_id in clean_runs_at(conn, base_sha, with_tests=False)
            if run_id not in truth_skip
        ]
        base_runs = len(base_ids)
        if not base_ids:
            base_excusal = "unknown_no_base_run"
        else:
            base_excusal = "applied"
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
    metrics = selection_metrics(mode_text, selected, outcomes, pairs, is_selected, passed_outcomes)
    failures_total = metrics["failures_total"]
    file_policy = mode_text.startswith(FILE_POLICY_PREFIX)

    escaped_pairs: set[tuple[str, str]] = set()
    excused = 0
    pre_existing = 0
    in_selected = 0
    not_selected = 0
    for nodeid, signature in pairs:
        if is_selected(nodeid):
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
    truth_joined = bool(truth_ids)
    recall_judgeable = failures_total > 0
    judged = truth_joined and recall_judgeable
    result: dict[str, Any] = {
        "run_id": selection_run_id,
        "pr": str(pr),
        "base_sha": base_sha,
        "head_sha": head_sha,
        "mode": mode_text,
        "selected": len(selected),
        "policy": "file" if file_policy else "nodeid",
        "base_excusal": base_excusal,
        "base_runs": base_runs,
        "truth_joined": truth_joined,
        "recall_judgeable": recall_judgeable,
        "judged": judged,
        "truth_runs": len(truth_ids),
        "escaped": len(escaped_pairs),
        "excused": excused,
        "pre_existing": pre_existing,
        "failures": not_selected,
        "failures_total": failures_total,
        "failures_in_selected": in_selected,
        "universe_size": metrics["universe_size"],
        "selected_fraction": metrics["selected_fraction"],
        "covered_fraction": metrics["covered_fraction"],
        "mode_consistent": metrics["mode_consistent"],
        "mode_issue": metrics["mode_issue"],
        "selected_in_run": metrics["selected_in_run"],
        "selected_passed": metrics["selected_passed"],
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
