"""Load truth outcomes and prior history rows for escape scoring."""

from __future__ import annotations

from typing import Any

from .escape_runs import clean_runs_at
from .selector_common import _FAIL_OUTCOMES, _PASS_OUTCOMES, _rows


def load_truth(
    conn: Any, head_sha: str | None, stage: str
) -> tuple[list[str], dict[str, set[str]], set[tuple[str, str]]]:
    truth_ids = clean_runs_at(conn, head_sha, with_tests=True, stage=stage)
    outcomes: dict[str, set[str]] = {}
    pairs: set[tuple[str, str]] = set()
    if truth_ids:
        marks = ", ".join("?" for _ in truth_ids)
        for nodeid, signature, outcome in _rows(
            conn,
            "SELECT t.nodeid, t.signature, lower(coalesce(t.outcome, ''))"  # noqa: S608
            " FROM test_results t JOIN runs r ON r.run_id = t.run_id"
            f" WHERE r.run_id IN ({marks})",
            truth_ids,
        ):
            node = str(nodeid)
            outcomes.setdefault(node, set()).add(str(outcome))
            if outcome in _FAIL_OUTCOMES:
                pairs.add((node, str(signature or "")))
    return truth_ids, outcomes, pairs


def load_prior(conn: Any, truth_ids: list[str], created: Any) -> dict[str, dict[str, Any]]:
    prior: dict[str, dict[str, Any]] = {}
    if created is None:
        return prior
    hist_sql = (
        "SELECT t.nodeid, lower(coalesce(t.outcome, '')), t.signature"
        " FROM test_results t JOIN runs r ON r.run_id = t.run_id"
        " WHERE r.started_at <= ?"
    )
    hist_params: list[Any] = [created]
    if truth_ids:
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
    return prior
