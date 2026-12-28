"""Selection matching and universe facts for escape scoring.

Split from escape_scoring so that module stays within its size budget: how a recorded selection
maps onto truth nodeids and the universe fractions it produces are one responsibility.
"""

from __future__ import annotations

from typing import Any

FILE_POLICY_PREFIX = "verify-changed:"
WHOLE_SUITE_MODE = "verify-changed:fallback"


def base_nodeid(nodeid: str) -> str:
    return nodeid.split("[", 1)[0]


def selection_matcher(mode: str, selected: set[str]) -> Any:
    if mode == WHOLE_SUITE_MODE:
        return lambda _nodeid: True
    if mode.startswith(FILE_POLICY_PREFIX):
        files = {item for item in selected if "::" not in item}
        ids = {item for item in selected if "::" in item}
        return lambda nodeid: (
            nodeid.partition("::")[0] in files or nodeid in ids or base_nodeid(nodeid) in ids
        )
    return lambda nodeid: nodeid in selected or base_nodeid(nodeid) in selected


def selection_metrics(
    mode: str,
    selected: set[str],
    outcomes: dict[str, set[str]],
    pairs: set[tuple[str, str]],
    is_selected: Any,
    passed: set[str],
) -> dict[str, Any]:
    covered = {node for node in outcomes if is_selected(node)}
    universe = len(outcomes)
    file_policy = mode.startswith(FILE_POLICY_PREFIX)
    whole = mode == WHOLE_SUITE_MODE
    covered_count = len(covered)
    numerator = len(selected) if not (whole or file_policy) else covered_count
    fraction = 1.0 if whole and universe else (numerator / universe if universe else 0.0)
    consistent = (universe > 0 and covered_count == universe) if mode == "all" else True
    issue = (
        ""
        if consistent
        else f"mode=all contradicts truth universe: {covered_count}/{universe} selected"
    )
    return {
        "covered": covered,
        "selected_in_run": covered_count,
        "selected_passed": sum(1 for n in covered if outcomes[n] <= passed),
        "universe_size": universe,
        "failures_total": len(pairs),
        "selected_fraction": fraction,
        "covered_fraction": covered_count / universe if universe else 0.0,
        "mode_consistent": consistent,
        "mode_issue": issue,
    }
